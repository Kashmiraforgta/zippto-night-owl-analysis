# AI usage log

| Date | What I asked | What came back | How I checked it | What was wrong |
|---|---|---|---|---|
| 24 Dec | Natural-language data chat (ask.py): % lift in night orders per user | AI computed lift as 12.97% instead of 14.85% | Compared to Q12 answer; traced the SQL | AI counted only users who placed a night order in the denominator, missing users with zero night orders; fixed by adding a note to the system prompt: use LEFT JOIN and count all assigned users |

**Note:** Three additional entries previously in this log could not be independently confirmed by the analyst and have been removed pending verification. See git history (commit 82beccc) for the removed entries.

**eval_ask.py score: 8/8 (100%)** — run 25 Dec 2026 against live DuckDB. All 8 questions passed, including the corrected lift question above.
