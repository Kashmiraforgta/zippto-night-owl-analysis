# Zippto Night Owl

**Decision: end free night delivery now.**
Night orders lose ₹21.52 each (day: +₹97.17). The free-delivery waiver lifted night orders per user by 14.85%, but that lift decayed from ~37% in week 9 to ~0% in week 16. Only Bengaluru is near break-even even without the waiver.

## Live dashboard

<https://zippto-night-owl-analysis-7xlrknt5nqsjvfmkpbappuc.streamlit.app/>

**Main file path:** `app/dashboard.py`

## Reports

| Document | Description |
|---|---|
| [report/Zippto_Night_Owl_Report.pdf](report/Zippto_Night_Owl_Report.pdf) | **Main report** |
| [report/uplift.md](report/uplift.md) | Uplift model and robustness check |
| [report/cfo_memo.md](report/cfo_memo.md) | One-page CFO memo — decision, evidence, risks |
| [report/answers.md](report/answers.md) | All 12 business questions with SQL queries and results |
| [report/experiment.md](report/experiment.md) | Experiment readout — balance checks, all metrics with CI and p-values, weekly novelty table, projection |
| [report/data_quality.md](report/data_quality.md) | 6-step data cleaning table |
| [report/forecast.md](report/forecast.md) | 4-week night order forecast by city |
| [report/forecast.csv](report/forecast.csv) | Forecast data (actual + forecast) |
| [report/ai_log.md](report/ai_log.md) | AI usage log — where AI helped, how checked, what was wrong |
| [notebooks/zippto_analysis.ipynb](notebooks/zippto_analysis.ipynb) | Cleaning and EDA notebook |
| [notebooks/zippto_uplift.ipynb](notebooks/zippto_uplift.ipynb) | Uplift modelling notebook |

## Run steps (in order)

```bash
pip install -r requirements.txt

# 1. Build the DuckDB database and data quality report
python run_pipeline.py

# 2. Generate the 12-question answer table
python make_answers.py

# 3. Generate the experiment readout
python experiment.py

# 4. Generate the demand forecast
python forecast.py

# 5. Launch the dashboard
streamlit run app/dashboard.py
```

## Data chat (optional)

Requires a [Groq](https://console.groq.com) API key.

Create `.streamlit/secrets.toml` (gitignored — never commit it):

```toml
LLM_API_KEY = "gsk_..."
```

```bash
# Ask a single question
python ask.py "Which city has the most negative night margin?"

# Run the evaluation suite (last run: 8/8, 100%)
python eval_ask.py
```

## Key numbers (verified from pipeline)

| Metric | Value |
|---|---|
| Cleaned delivered orders (all 16 weeks) | 316,981 |
| Night margin per order (since launch) | −₹21.52 |
| Day margin per order (since launch) | +₹97.17 |
| Free-delivery lift in night orders per user | +14.85% |
| Data chat eval score | 8/8 (100%) |
