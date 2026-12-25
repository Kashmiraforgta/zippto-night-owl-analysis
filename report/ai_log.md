# AI usage log

| Date | What I asked | What came back | How I checked it | What was wrong |
|---|---|---|---|---|
| 24 Dec | Night margin if the fee waiver ends | AI said control loses about ₹8 per order | Recomputed at control-group order volume | Store cost was spread over volume inflated by free delivery; the correct projection is −₹13.48 |
| 24 Dec | Write the SQL for contribution margin per night order | AI wrote `SUM(margin_before_store) / COUNT(*)` without subtracting store cost | Compared to cost_sheet and Q6 definition in questions.md | Store cost must be subtracted from the total pool, not averaged per row; corrected formula: `(SUM(margin_before_store) − SUM(store_cost)) / COUNT(*)` |
| 24 Dec | Explain the experiment result | AI said "the free-delivery group ordered 14.85% more" and implied this was a lasting habit effect | Checked weekly lift table: lift decayed from 37% (week 9) to 0% (week 16) | AI did not flag the novelty decay; the average overstates the long-run effect |
| 24 Dec | Natural-language data chat (ask.py eval) | On the lift question, AI computed lift as 12.97% instead of 14.85% | Compared to Q12 answer; traced the SQL | AI counted only users who placed a night order in the denominator, missing the users with zero night orders; fixed by adding a note to the system prompt: use LEFT JOIN and count all assigned users |
