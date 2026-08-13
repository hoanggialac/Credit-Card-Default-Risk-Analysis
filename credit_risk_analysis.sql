-- ============================================================================
-- Credit Card Default Risk & Customer Portfolio Analysis
-- Step 2: PostgreSQL Business & Risk Analysis
--
-- Input: data/credit_card_clean.csv (customers)  and  data/credit_card_monthly.csv
-- (monthly_payments), produced by credit_risk_analysis.py
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 0. SCHEMA + LOAD
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS monthly_payments;
DROP TABLE IF EXISTS customers;
CREATE TABLE customers (
    customer_id           INT PRIMARY KEY,
    limit_bal              NUMERIC,
    sex                    SMALLINT,
    education              SMALLINT,
    marriage               SMALLINT,
    age                    SMALLINT,
    age_group              TEXT,
    credit_limit_segment   TEXT,
    avg_bill_amount        NUMERIC,
    avg_payment_amount     NUMERIC,
    months_delayed         SMALLINT,
    max_payment_delay      SMALLINT,
    payment_ratio          NUMERIC,
    risk_segment           TEXT,
    default_next_month     SMALLINT
);

CREATE TABLE monthly_payments (
    customer_id  INT REFERENCES customers(customer_id),
    month_index  SMALLINT,   -- 1 = oldest month (April) ... 6 = most recent (September)
    pay_status   SMALLINT,   -- -2/-1/0 = no documented delay, 1-8 = months delinquent
    bill_amt     NUMERIC,
    pay_amt      NUMERIC,
    PRIMARY KEY (customer_id, month_index)
);

-- \copy customers FROM 'data/credit_card_clean.csv' WITH (FORMAT csv, HEADER true);
-- \copy monthly_payments FROM 'data/credit_card_monthly.csv' WITH (FORMAT csv, HEADER true);


-- ----------------------------------------------------------------------------
-- Q1. Which customer segments have the highest default rate?
-- ----------------------------------------------------------------------------
SELECT
    risk_segment,
    credit_limit_segment,
    COUNT(*)                                            AS customers,
    ROUND(AVG(default_next_month)::numeric, 4)          AS default_rate,
    RANK() OVER (ORDER BY AVG(default_next_month) DESC) AS default_rate_rank
FROM customers
GROUP BY risk_segment, credit_limit_segment
ORDER BY default_rate_rank;


-- ----------------------------------------------------------------------------
-- Q2. How does repeated delinquency (delay in consecutive months) affect
--     default risk? Uses LAG() on the monthly panel to flag customers who
--     were delinquent (pay_status >= 1) in two consecutive months.
-- ----------------------------------------------------------------------------
WITH monthly_with_lag AS (
    SELECT
        customer_id,
        month_index,
        pay_status,
        LAG(pay_status) OVER (PARTITION BY customer_id ORDER BY month_index) AS prev_pay_status
    FROM monthly_payments
),
consecutive_flags AS (
    SELECT
        customer_id,
        COUNT(*) FILTER (
            WHERE pay_status >= 1 AND prev_pay_status >= 1
        ) AS consecutive_delay_months
    FROM monthly_with_lag
    GROUP BY customer_id
)
SELECT
    CASE WHEN cf.consecutive_delay_months >= 1 THEN 'Had consecutive-month delay'
         ELSE 'No consecutive-month delay' END          AS delinquency_pattern,
    COUNT(*)                                             AS customers,
    ROUND(AVG(c.default_next_month)::numeric, 4)         AS default_rate
FROM consecutive_flags cf
JOIN customers c ON c.customer_id = cf.customer_id
GROUP BY delinquency_pattern
ORDER BY default_rate DESC;


-- ----------------------------------------------------------------------------
-- Q3. Which accounts show potential early-warning signals?
--     Rule: currently High risk, but still has a moderate-to-good
--     payment_ratio -- i.e. risk is emerging in payment timing before it
--     shows up in the amounts paid. RANK() surfaces the highest-exposure
--     accounts within that group for a risk team to review first.
-- ----------------------------------------------------------------------------
SELECT
    customer_id,
    limit_bal,
    risk_segment,
    months_delayed,
    max_payment_delay,
    payment_ratio,
    RANK() OVER (ORDER BY limit_bal DESC) AS exposure_rank
FROM customers
WHERE risk_segment = 'High'
  AND payment_ratio >= 0.5
ORDER BY exposure_rank
LIMIT 50;


-- ----------------------------------------------------------------------------
-- Q4. How do payment-to-bill ratios differ between default and
--     non-default customers?
-- ----------------------------------------------------------------------------
SELECT
    CASE WHEN default_next_month = 1 THEN 'Default' ELSE 'No Default' END AS outcome,
    ROUND(AVG(payment_ratio)::numeric, 4)   AS avg_payment_ratio,
    ROUND(MIN(payment_ratio)::numeric, 4)   AS min_payment_ratio,
    ROUND(MAX(payment_ratio)::numeric, 4)   AS max_payment_ratio
FROM customers
WHERE payment_ratio IS NOT NULL
GROUP BY outcome;


-- ----------------------------------------------------------------------------
-- Q5. Default rate trend check: does the most recent month's payment status
--     (month_index = 6) predict default better than older months? Compares
--     default rate by pay_status for the most recent vs. oldest month.
-- ----------------------------------------------------------------------------
WITH recent_vs_oldest AS (
    SELECT
        mp.customer_id,
        MAX(CASE WHEN mp.month_index = 6 THEN mp.pay_status END) AS recent_pay_status,
        MAX(CASE WHEN mp.month_index = 1 THEN mp.pay_status END) AS oldest_pay_status
    FROM monthly_payments mp
    GROUP BY mp.customer_id
)
SELECT
    r.recent_pay_status,
    r.oldest_pay_status,
    COUNT(*)                                     AS customers,
    ROUND(AVG(c.default_next_month)::numeric, 4) AS default_rate
FROM recent_vs_oldest r
JOIN customers c ON c.customer_id = r.customer_id
GROUP BY r.recent_pay_status, r.oldest_pay_status
ORDER BY r.recent_pay_status, r.oldest_pay_status;
