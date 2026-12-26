# Zippto Night Owl: are late-night orders making or losing money?

**Short answer: night orders lose money, and free delivery did not fix it.**

## Links

| What | Link |
|---|---|
| Report (PDF) | <paste GitHub link to outputs/Zippto_Night_Owl_Report.pdf> |
| CFO memo, 1 page (PDF) | <paste GitHub link to outputs/CFO_memo.pdf> |
| Live dashboard | <paste Streamlit link> |

## What I found

1. **Night orders lose ₹24.4 each.** Day orders earn ₹94.9 each. Each night order makes ₹45.9, but the stores cost ₹2,300 a night. A store needs about 50 orders a night to break even and gets about 33.
2. **Free delivery did not build a habit.** At first, free-delivery customers ordered 37% more at night. By week 16 the extra was about zero. The extra orders also lost money, because the ₹25 fee was gone.
3. **Night customers don't order more in the daytime.**
4. **My advice:** stop free night delivery, don't open more night stores, and cut night stores in Gurugram and Hyderabad. Bengaluru and Mumbai are close to break-even.

## Folder guide

| Folder / file | What it is |
|---|---|
| `outputs/` | The report and CFO memo (PDF) |
| `dashboard/app.py` | The dashboard (Streamlit) |
| `sql/01_clean_and_margin.sql` | Cleaning and margin in SQL |
| `sql/02_questions.sql` | The 12 questions in SQL |
| `src/` | The Python scripts, one per step |
| `data_clean/` | Result tables and the cleaning log |
| `run_all.py` | Runs every step in order |

## How to run it

1. Download the data from  
   https://github.com/neeraj0786/aiopen-r2-datasets/releases/download/v1/zippto_night_owl_v1.zip  
   and unzip the 7 files into a folder called `raw/`.
2. Install and run:

```
pip install -r requirements.txt
python run_all.py
streamlit run dashboard/app.py
```

You can open the dashboard without step 1, because its data file is already in the repo.

## What I cleaned

| Problem | Rows | Fix |
|---|---|---|
| City spelled 13 different ways | 102,359 | Mapped to 4 cities |
| Two systems, two time zones (legacy = UTC, app = IST) | 102,224 | Converted everything to IST |
| Same order saved twice | 3,702 | Kept one |
| Test orders | 900 | Removed |
| Refunds saved as separate negative rows | 10,005 | Attached to the original order |
| Cancelled orders | 8,661 | Left out of sales and margin |

The time zone fix matters most. Without it, 17,710 orders would count as night or day wrongly.

Final result: **316,981 delivered orders.**

## How margin is calculated

```
net revenue = 22% × (GMV − refunds − discount) + delivery fee
margin      = net revenue − rider cost − ₹7 packaging − night store cost
```

Night store cost is ₹2,300 per store per night, shared across that store's orders that night.

## How the experiment was read

- 42,000 customers were split about 50/50. Free delivery applied to night orders only.
- The split was fair: group sizes, cities and past ordering all matched.
- I compared the two groups with 95% confidence ranges, and checked week by week for a "new and exciting" effect.

## The 12 questions

Night = 00:00 to 04:00 IST. "Since launch" = from 28 Sep 2026. Each answer was worked out in SQL and again in Python, and the two match.

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning | 316,981 |
| 2 | Net GMV by city since launch | Bengaluru ₹32,123,772; Mumbai ₹29,164,027; Gurugram ₹17,017,373; Hyderabad ₹16,815,853 |
| 3 | Night share of orders | 16.89% |
| 4 | Average order value (night / day) | ₹475.08 / ₹575.30 |
| 5 | On-time % (night / day) | 80.31% / 66.58% |
| 6 | Margin per order (night / day) | −₹24.36 / ₹94.88 |
| 7 | Worst city for night margin | Hyderabad (−₹54.67) |
| 8 | Night repeat rate | 85.72% |
| 9 | Refund rate (night / day) | 2.72% / 1.81% |
| 10 | Duplicate rows removed | 3,702 |
| 11 | Raw rows in UTC | 102,224 |
| 12 | Night orders per user (free / control) | 0.7467 / 0.6501, a +14.85% lift |

## Things I assumed

- Cancelled orders cost nothing, because I don't know if a rider was sent.
- A refund reduces revenue by 22% of the refunded amount, and the delivery fee is not refunded.
- Rider cost is the flat figure from the cost sheet.
- Only 8 weeks of data after launch, so a later change can't be ruled out.
- Running fewer stores per city is untested and needs a pilot first.

## What is not included

- The "ask the data" chat (optional bonus).
- The dataset has no items or promos tables, so I used only the promo code on each order.

## AI use

I used Claude to help write and check the code. I checked it by running the SQL and Python separately and comparing results, and by testing the cleaned data against rules I did not use when cleaning (for example, no night orders at stores that are closed at night). The AI made mistakes, which are described in the report.
