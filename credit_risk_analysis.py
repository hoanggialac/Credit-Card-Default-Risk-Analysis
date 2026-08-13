"""
Credit Card Default Risk & Customer Portfolio Analysis
--------------------------------------------------------
Step 1: Data Cleaning, Feature Engineering, and Exploratory Data Analysis

Source data : UCI "Default of Credit Card Clients" dataset (Taiwan, 30,000 customers)
Output      : data/credit_card_clean.csv     -> one row per customer (dimension + features)
              data/credit_card_monthly.csv   -> one row per customer per month (fact table)
              images/*.png                   -> EDA charts

Both output tables are designed to be loaded into PostgreSQL and joined
in credit_risk_analysis.sql (customers JOIN monthly_payments).
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_style("whitegrid")
pd.set_option("display.width", 120)

RAW_PATH = "data/credit_card_raw.xls"
CLEAN_CUSTOMERS_PATH = "data/credit_card_clean.csv"
CLEAN_MONTHLY_PATH = "data/credit_card_monthly.csv"
IMAGES_DIR = "images"

# ---------------------------------------------------------------------------
# 1. IMPORT
# ---------------------------------------------------------------------------
print("=" * 70)
print("STEP 1: IMPORT")
print("=" * 70)

df = pd.read_excel(RAW_PATH, header=1)
print(f"Raw shape: {df.shape}")

# ---------------------------------------------------------------------------
# 2. INSPECT
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 2: INSPECT")
print("=" * 70)

print("Nulls per column (total):", df.isnull().sum().sum())
print("Duplicate customer IDs:", df["ID"].duplicated().sum())
print("\nEDUCATION raw distribution:\n", df["EDUCATION"].value_counts().sort_index())
print("\nMARRIAGE raw distribution:\n", df["MARRIAGE"].value_counts().sort_index())

# ---------------------------------------------------------------------------
# 3. CLEAN
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 3: CLEAN")
print("=" * 70)

df = df.rename(columns={
    "ID": "customer_id",
    "PAY_0": "PAY_1",  # fix original dataset's inconsistent naming (PAY_0 is actually month 1 / most recent)
    "default payment next month": "default_next_month",
})

# EDUCATION: documented values are 1=grad school, 2=university, 3=high school, 4=others.
# 0, 5, 6 are undocumented -> fold into "others" (4).
df["EDUCATION"] = df["EDUCATION"].replace({0: 4, 5: 4, 6: 4})

# MARRIAGE: documented values are 1=married, 2=single, 3=others.
# 0 is undocumented -> fold into "others" (3).
df["MARRIAGE"] = df["MARRIAGE"].replace({0: 3})

print("EDUCATION cleaned distribution:\n", df["EDUCATION"].value_counts().sort_index())
print("\nMARRIAGE cleaned distribution:\n", df["MARRIAGE"].value_counts().sort_index())

# ---------------------------------------------------------------------------
# 4. VALIDATE
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 4: VALIDATE")
print("=" * 70)

assert df["customer_id"].is_unique, "customer_id is not unique"
assert df["EDUCATION"].isin([1, 2, 3, 4]).all(), "EDUCATION still has undocumented values"
assert df["MARRIAGE"].isin([1, 2, 3]).all(), "MARRIAGE still has undocumented values"
assert df["default_next_month"].isin([0, 1]).all(), "target column has unexpected values"
print("All validation checks passed.")

# ---------------------------------------------------------------------------
# 5. FEATURE ENGINEERING
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 5: FEATURE ENGINEERING")
print("=" * 70)

pay_cols = ["PAY_1", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]
bill_cols = [f"BILL_AMT{i}" for i in range(1, 7)]
paid_cols = [f"PAY_AMT{i}" for i in range(1, 7)]

# age_group
df["age_group"] = pd.cut(
    df["AGE"],
    bins=[20, 29, 39, 49, 59, 100],
    labels=["20-29", "30-39", "40-49", "50-59", "60+"],
)

# credit_limit_segment (tertiles of LIMIT_BAL)
df["credit_limit_segment"] = pd.qcut(
    df["LIMIT_BAL"], q=3, labels=["Low", "Medium", "High"]
)

# avg_bill_amount / avg_payment_amount
df["avg_bill_amount"] = df[bill_cols].mean(axis=1).round(2)
df["avg_payment_amount"] = df[paid_cols].mean(axis=1).round(2)

# months_delayed: count of months where PAY_x >= 1 (an actual reported delay)
# NOTE: -2 and -1 are undocumented / "no delay" values in the source data;
# only values >= 1 represent a documented payment delay in months.
df["months_delayed"] = (df[pay_cols] >= 1).sum(axis=1)

# max_payment_delay: worst delay observed, floored at 0 (no negative "delay")
df["max_payment_delay"] = df[pay_cols].clip(lower=0).max(axis=1)

# payment_ratio: total paid / total billed across the 6 months.
# Guards against divide-by-zero / negative bill totals (credit balance, overpayment)
total_paid = df[paid_cols].sum(axis=1)
total_billed = df[bill_cols].sum(axis=1)
df["payment_ratio"] = np.where(total_billed > 0, (total_paid / total_billed).round(3), np.nan)

# risk_segment: rule-based (NOT a predictive model), consistent with descriptive/diagnostic scope
def assign_risk_segment(row):
    if row["max_payment_delay"] >= 2 or row["months_delayed"] >= 3:
        return "High"
    elif row["max_payment_delay"] == 1 or 1 <= row["months_delayed"] <= 2:
        return "Moderate"
    else:
        return "Low"

df["risk_segment"] = df.apply(assign_risk_segment, axis=1)
df["risk_segment"] = pd.Categorical(df["risk_segment"], categories=["Low", "Moderate", "High"], ordered=True)

print("risk_segment distribution:\n", df["risk_segment"].value_counts())

# had_consecutive_delay: flags customers delinquent (PAY_x >= 1) in two back-to-back
# months. Computed here (not in DAX) because Power BI has no simple LAG() equivalent
# for row-by-row sequential comparison -- this mirrors the SQL LAG() query and lets
# the Power BI dashboard just plot the flag directly.
consecutive = pd.Series(False, index=df.index)
for a, b in zip(pay_cols[:-1], pay_cols[1:]):
    consecutive = consecutive | ((df[a] >= 1) & (df[b] >= 1))
df["had_consecutive_delay"] = np.where(consecutive, "Had consecutive-month delay", "No consecutive-month delay")

print("had_consecutive_delay distribution:\n", df["had_consecutive_delay"].value_counts())

# payment_status: manager-friendly bucketed version of months_delayed, for a
# Power BI slicer (raw 0-6 integers aren't a natural filter for a non-technical user)
def bucket_payment_status(months):
    if months == 0:
        return "On Time"
    elif months <= 2:
        return "Minor Delay"
    else:
        return "Major Delay"

df["payment_status"] = df["months_delayed"].apply(bucket_payment_status)
df["payment_status"] = pd.Categorical(df["payment_status"], categories=["On Time", "Minor Delay", "Major Delay"], ordered=True)

# ---------------------------------------------------------------------------
# 6. EDA
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 6: EXPLORATORY DATA ANALYSIS")
print("=" * 70)

overall_default_rate = df["default_next_month"].mean()
print(f"Overall default rate: {overall_default_rate:.2%}")

by_risk = df.groupby("risk_segment", observed=True)["default_next_month"].agg(["mean", "count"])
by_risk.columns = ["default_rate", "customers"]
print("\nDefault rate by risk_segment:\n", by_risk)

by_age = df.groupby("age_group", observed=True)["default_next_month"].mean()
print("\nDefault rate by age_group:\n", by_age)

by_limit = df.groupby("credit_limit_segment", observed=True)["default_next_month"].mean()
print("\nDefault rate by credit_limit_segment:\n", by_limit)

by_delay = df.groupby("months_delayed")["default_next_month"].mean()
print("\nDefault rate by months_delayed:\n", by_delay)

# --- Chart 1: Default rate by risk segment ---
plt.figure(figsize=(6, 4))
sns.barplot(x=by_risk.index, y=by_risk["default_rate"], hue=by_risk.index,
            palette=["#2ecc71", "#f1c40f", "#e74c3c"], legend=False)
plt.title("Default Rate by Risk Segment")
plt.ylabel("Default Rate")
plt.xlabel("Risk Segment")
plt.tight_layout()
plt.savefig(f"{IMAGES_DIR}/default_rate_by_risk_segment.png", dpi=150)
plt.close()

# --- Chart 2: Default rate by months delayed ---
plt.figure(figsize=(7, 4))
sns.barplot(x=by_delay.index, y=by_delay.values, color="#3498db")
plt.title("Default Rate by Number of Months Delayed (of last 6)")
plt.ylabel("Default Rate")
plt.xlabel("Months Delayed")
plt.tight_layout()
plt.savefig(f"{IMAGES_DIR}/default_rate_by_months_delayed.png", dpi=150)
plt.close()

# --- Chart 3: Default rate by credit limit segment ---
plt.figure(figsize=(6, 4))
sns.barplot(x=by_limit.index, y=by_limit.values, color="#9b59b6")
plt.title("Default Rate by Credit Limit Segment")
plt.ylabel("Default Rate")
plt.xlabel("Credit Limit Segment")
plt.tight_layout()
plt.savefig(f"{IMAGES_DIR}/default_rate_by_credit_limit.png", dpi=150)
plt.close()

# --- Chart 4: Default rate by age group ---
plt.figure(figsize=(7, 4))
sns.barplot(x=by_age.index, y=by_age.values, color="#e67e22")
plt.title("Default Rate by Age Group")
plt.ylabel("Default Rate")
plt.xlabel("Age Group")
plt.tight_layout()
plt.savefig(f"{IMAGES_DIR}/default_rate_by_age_group.png", dpi=150)
plt.close()

print(f"\nSaved 4 EDA charts to {IMAGES_DIR}/")

# ---------------------------------------------------------------------------
# 7. EXPORT: customers table (wide, one row per customer)
# ---------------------------------------------------------------------------
customers_cols = [
    "customer_id", "LIMIT_BAL", "SEX", "EDUCATION", "MARRIAGE", "AGE",
    "age_group", "credit_limit_segment",
    "avg_bill_amount", "avg_payment_amount",
    "months_delayed", "max_payment_delay", "payment_ratio", "payment_status",
    "had_consecutive_delay",
    "risk_segment", "default_next_month",
]
customers = df[customers_cols].rename(columns={
    "LIMIT_BAL": "limit_bal", "SEX": "sex", "EDUCATION": "education",
    "MARRIAGE": "marriage", "AGE": "age",
})
customers.to_csv(CLEAN_CUSTOMERS_PATH, index=False)
print(f"\nSaved customers table: {CLEAN_CUSTOMERS_PATH}  ({customers.shape[0]} rows, {customers.shape[1]} cols)")

# ---------------------------------------------------------------------------
# 8. EXPORT: monthly_payments table (long, one row per customer per month)
# ---------------------------------------------------------------------------
# original suffix 1 = most recent month (Sept), suffix 6 = oldest (April)
# month_index is reversed so it increases chronologically (1 = oldest -> 6 = most recent)
# this makes ORDER BY month_index ASC the correct order for LAG()/window functions in SQL
monthly_frames = []
for suffix in range(1, 7):
    month_index = 7 - suffix
    frame = pd.DataFrame({
        "customer_id": df["customer_id"],
        "month_index": month_index,
        "pay_status": df[f"PAY_{suffix}"],
        "bill_amt": df[f"BILL_AMT{suffix}"],
        "pay_amt": df[f"PAY_AMT{suffix}"],
    })
    monthly_frames.append(frame)

monthly = pd.concat(monthly_frames, ignore_index=True).sort_values(["customer_id", "month_index"])
monthly.to_csv(CLEAN_MONTHLY_PATH, index=False)
print(f"Saved monthly_payments table: {CLEAN_MONTHLY_PATH}  ({monthly.shape[0]} rows, {monthly.shape[1]} cols)")

print("\nDone.")
