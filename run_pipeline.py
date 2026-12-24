"""Build the cleaned DuckDB database and the data quality report."""
import io
import urllib.request
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
DATA = ROOT / "data"
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"


def download():
    if (DATA / "orders.csv").exists():
        return
    DATA.mkdir(exist_ok=True)
    with urllib.request.urlopen(URL) as resp:
        archive = zipfile.ZipFile(io.BytesIO(resp.read()))
    for name in archive.namelist():
        if not name.endswith("/"):
            (DATA / Path(name).name).write_bytes(archive.read(name))


def check(con):
    one = lambda q: con.execute(q).fetchone()[0]
    assert one("SELECT count(*) FROM stg_orders WHERE city IS NULL") == 0, "unmapped city"
    assert one("SELECT count(*) - count(DISTINCT order_id) FROM orders_clean") == 0, "duplicate ids"
    assert one("""SELECT count(*) FROM (SELECT order_id FROM stg_orders GROUP BY 1
        HAVING count(DISTINCT (customer_id, store_id, city, created_at_ist, status, gmv, discount)) > 1)""") == 0, "conflicting duplicates"
    assert one("SELECT count(*) FROM refunds r ANTI JOIN orders_clean o USING (order_id)") == 0, "orphan refunds"


def write_report(con):
    one = lambda q: con.execute(q).fetchone()[0]
    lines = ["# Data quality", "", "| Step | Issue | Rows before | Rows affected | Rows after | Fix |", "|---|---|---|---|---|---|"]
    rows = one("SELECT count(*) FROM raw_orders")
    for step, issue, n, fix in con.execute("SELECT * FROM dq_issues ORDER BY step").fetchall():
        after = rows - n if step >= 3 else rows  # steps 1-2 edit values, they remove nothing
        lines.append(f"| {step} | {issue} | {rows:,} | {n:,} | {after:,} | {fix} |")
        rows = after
    assert rows == one("SELECT count(*) FROM orders_clean"), "row counts do not tie out"
    raw_test = one("SELECT count(*) FROM stg_orders WHERE is_test")
    lines += ["", f"Test orders number {raw_test:,} in the raw file, including duplicate copies."]
    (ROOT / "report" / "data_quality.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    import os
    os.chdir(ROOT)
    download()
    con = duckdb.connect("data/zippto.duckdb")
    for f in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(f.read_text(encoding="utf-8"))
    check(con)
    write_report(con)
    print((ROOT / "report" / "data_quality.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
