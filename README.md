# Zippto Night Owl — late-night orders: making or losing money?

**Answer:** Night orders lose ₹24.4/order after store cost (+₹45.9 before it; daytime +₹94.9). Free night delivery's lift decayed from +37% to ~0% over 8 weeks and cost ₹24.6 per night order. Recommendation: end free delivery, don't expand, shrink the footprint in Gurugram/Hyderabad.

| Deliverable | Where |
|---|---|
| Report (M1-M5, M7, bonus) | `outputs/Zippto_Night_Owl_Report.pdf` |
| CFO memo (M6) | `outputs/CFO_memo.pdf` |
| Dashboard (M5) | `dashboard/app.py` → deploy to Streamlit Community Cloud, add URL here |
| SQL (DuckDB) | `sql/01_clean_and_margin.sql` |
| Python pipeline | `src/clean.py` → `economics.py` → `experiment.py` → `analysis_extra.py` → `policy_forecast.py` → `charts.py` → `make_pdfs.py` |
| Cleaning audit log | `data_clean/dq_log.csv` |

## Reproduce
```
pip install -r requirements.txt
# put the 7 raw files from the dataset zip in ./raw  (and edit RAW/OUT paths at top of src/*.py)
python src/clean.py raw data_clean && python src/economics.py && python src/experiment.py
streamlit run dashboard/app.py
```
SQL and pandas reconcile exactly (29,343 night orders, −₹24.363/order).

## Open item
M3 (12 business questions): the provided dataset zip has no question list, items table or promos table. Add the questions to `sql/02_questions.sql` and the answer table in the report.
