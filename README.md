# Zippto Night Owl

**Decision: end free night delivery now.**
Night orders lose ₹21.52 each (day: +₹97.17). The free-delivery waiver lifted night orders per user by 14.85%, but that lift decayed from ~37% in week 9 to ~0% in week 16. Only Bengaluru is near break-even even without the waiver.

## Reports

| Document | Description |
|---|---|
| [report/report.md](report/report.md) | Full analysis: data quality, margin build-up, 12 answers, experiment, day-ordering bonus, uplift, decision, limitations |
| [report/cfo_memo.md](report/cfo_memo.md) | One-page CFO memo |
| [report/answers.md](report/answers.md) | All 12 business questions with SQL queries |
| [report/experiment.md](report/experiment.md) | Experiment readout and projection |
| [report/data_quality.md](report/data_quality.md) | Data cleaning steps |
| [notebooks/zippto_analysis.ipynb](notebooks/zippto_analysis.ipynb) | Cleaning and EDA notebook |

Live dashboard: <!-- add Streamlit Cloud URL after deployment -->

## Run steps (in order)

```bash
pip install -r requirements.txt

# 1. Build the DuckDB database and data quality report
python run_pipeline.py

# 2. Generate the 12-question answer table
python make_answers.py

# 3. Generate the experiment readout
python experiment.py

# 4. Generate the full analysis report
python report.py

# 5. Launch the dashboard
streamlit run app/dashboard.py
```

## Data chat (optional)

Requires a [Groq](https://console.groq.com) API key.

Create `.streamlit/secrets.toml` (this file is gitignored — never commit it):

```toml
LLM_API_KEY = "gsk_..."
LLM_MODEL   = "llama3-70b-8192"
```

Then:

```bash
# Ask a single question
python ask.py "Which city has the most negative night margin?"

# Run the evaluation suite
python eval_ask.py
```

## Key numbers (verified from pipeline)

| Metric | Value |
|---|---|
| Cleaned delivered orders (all 16 weeks) | 316,981 |
| Night margin per order (since launch) | −₹21.52 |
| Day margin per order (since launch) | +₹97.17 |
| Free-delivery lift in night orders per user | +14.85% |
