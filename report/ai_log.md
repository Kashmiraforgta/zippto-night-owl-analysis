# AI usage log

AI helped with cleaning logic, SQL, analysis code, the dashboard and drafting. Numbers were checked by rerunning them and comparing row counts.

| Date | What I asked | What came back | How I checked it | What was wrong |
|---|---|---|---|---|
| 24 Dec | Night margin if the fee waiver ends | AI said control loses about ₹8 per order | Recomputed at control-group order volume | Store cost was spread over volume raised by free delivery; the projection is −₹13.48 |
| 24 Dec | Interpret the uplift model | AI said there was a weak but real targeting pattern | Re-ran over 10 data splits | The result depended on one split; no reliable segment |
| 24 Dec | Natural-language data chat (ask.py): % lift in night orders per user | AI computed lift as 12.97% instead of 14.85% | Compared to Q12 answer; traced the SQL | AI counted only users who placed a night order in the denominator, missing users with zero night orders; fixed by adding a note to the system prompt: use LEFT JOIN and count all assigned users |
