# Credit Card Default Risk & Customer Portfolio Analysis

## Business Problem
A financial institution wants to identify which customer segments carry
higher credit default risk and understand what payment behaviors are
associated with missed payments, so risk teams can monitor high-risk
accounts more proactively and support data-driven credit decisions.

This is a **descriptive and diagnostic analytics** project. It identifies
patterns and associations in historical data. It does not build a
predictive model, and its findings describe *association*, not *causation*.

## Data
[UCI "Default of Credit Card Clients" dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients):
30,000 credit card customers in Taiwan, 25 raw fields covering credit limit,
demographics, 6 months of payment status, billed amounts, and paid amounts.

## Methodology
`Import → Inspect → Clean → Validate → Feature Engineering → EDA → SQL Analysis → Dashboard`

**1. Python (Pandas, NumPy, Matplotlib/Seaborn)**: `credit_risk_analysis.py`
- Cleaned undocumented category codes in `EDUCATION` and `MARRIAGE`
- Renamed the inconsistently-labeled `PAY_0` column to `PAY_1`
- Engineered features: `age_group`, `credit_limit_segment`, `avg_bill_amount`,
  `avg_payment_amount`, `months_delayed`, `max_payment_delay`, `payment_ratio`,
  and a rule-based `risk_segment` (Low / Moderate / High)
- Also derives `had_consecutive_delay` (2 back-to-back delinquent months, mirrors
  the SQL `LAG()` finding) and `payment_status` (a manager-friendly bucketed
  version of `months_delayed`: On Time / Minor Delay / Major Delay)
- Reshaped the 6 months of payment history into a long/tidy monthly panel
  so time-based patterns can be analyzed with SQL window functions
- Output: `data/credit_card_clean.csv` (customers) and
  `data/credit_card_monthly.csv` (monthly panel)

**2. PostgreSQL (CTEs, window functions, JOINs)**: `credit_risk_analysis.sql`
- Joins the customer and monthly tables to answer 5 business questions
- Uses `LAG()` to detect consecutive-month delinquency and `RANK()` to
  surface the highest-exposure accounts within a risk segment

**3. Power BI**: 3-page interactive dashboard (Executive Overview, Risk
Drivers, Customer Segmentation), with slicers for age, credit
limit, risk segment, and payment status synced across all pages. Build guide
and custom theme: `dashboard/POWERBI_BUILD_GUIDE.md`

## Dashboard

Built in Power BI, 3 pages, slicers synced across all pages.

**Executive Overview**
![Executive Overview](images/dashboard_executive_overview.png)

**Risk Drivers**
![Risk Drivers](images/dashboard_risk_drivers.png)

**Customer Segmentation**
![Customer Segmentation](images/dashboard_customer_segmentation.png)

## Key Findings
- Overall default rate: **22.1%** across 30,000 customers
- Default rate by risk segment: **Low 11.7% → Moderate 25.0% → High 46.3%**
- Customers with a delinquency in two *consecutive* months default at
  **53.5%**, vs. **15.5%** for customers without a consecutive-month delay.
  This is the strongest early-warning signal found in the data.
- Default rate falls as credit limit rises: **Low-limit 30.1% → High-limit 14.7%**
- Default rate is fairly flat by age except a rise among customers 60+ (28.3%)

## Recommendations
- Flag accounts with 2+ *consecutive* months of payment delay for proactive
  outreach. This pattern is a stronger signal than an isolated late payment.
- Prioritize monitoring capacity on the High risk segment (46.3% default
  rate, ~28% of the portfolio) rather than spreading review effort evenly
- Treat `payment_ratio` as a supporting signal, not a standalone rule. It
  is right-skewed by a small number of customers with very low billed
  amounts, so extreme values should be reviewed rather than auto-flagged.

## Repository Structure
```
credit-card-risk-analysis/
├── data/
│   ├── credit_card_raw.xls          # original UCI dataset
│   ├── credit_card_clean.csv        # cleaned, one row per customer
│   └── credit_card_monthly.csv      # cleaned, one row per customer per month
├── credit_risk_analysis.py          # cleaning, feature engineering, EDA
├── credit_risk_analysis.sql         # CTEs, window functions, business questions
├── images/                          # EDA charts
├── dashboard/
│   ├── Credit_Risk_Dashboard.pbix   # Power BI dashboard (built in Desktop)
│   ├── Credit_Risk_PowerBI_Theme.json  # custom brand theme for Power BI
│   └── POWERBI_BUILD_GUIDE.md       # DAX measures + page-by-page visual spec
├── Credit_Risk_Excel_Summary.xlsx
├── Credit_Risk_Analysis.pptx
├── Credit_Risk_Report.docx
├── index.html
└── README.md
```

## Tools
Python (Pandas, NumPy, Matplotlib, Seaborn) · PostgreSQL · Power BI

## Author
Gia Lac Hoang · [LinkedIn](https://linkedin.com/in/gia-lac-hoang-a38704312) · [GitHub](https://github.com/hoanggialac)
