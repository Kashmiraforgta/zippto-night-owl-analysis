# Zippto Night Owl

Are Zippto's late-night (00:00–04:00 IST) orders making or losing money?

## Run

    pip install -r requirements.txt
    python run_pipeline.py

The script downloads the dataset into `data/` if it is missing, builds `data/zippto.duckdb` and writes `report/data_quality.md`.

## Layout

| Folder | Contents |
|---|---|
| `sql/` | Loading, cleaning and analysis queries |
| `notebooks/` | Experiment readout and ML |
| `app/` | Streamlit dashboard |
| `report/` | Data quality log, report, CFO memo, AI log |

## Status

- [x] Cleaning (M1)
- [ ] 12 questions (M3)
- [ ] Unit economics (M2)
- [ ] Experiment (M4)
- [ ] Dashboard (M5)
- [ ] CFO memo (M6) and AI log (M7)
