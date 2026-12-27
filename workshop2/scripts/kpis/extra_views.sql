-- Extra dashboard views. Run after Views.sql (it creates the analytics schema).
CREATE OR REPLACE VIEW analytics.vw_extra_weekly_hours AS
SELECT week_start, ROUND(AVG(hours_worked), 2) AS avg_hours
FROM core.weekly_workload
GROUP BY week_start;

CREATE OR REPLACE VIEW analytics.vw_extra_monthly_absence AS
SELECT DATE_TRUNC('month', absence_date)::DATE AS month,
       absence_type,
       COUNT(*) AS events,
       SUM(duration_days) AS days
FROM core.absences
GROUP BY 1, 2;

CREATE OR REPLACE VIEW analytics.vw_extra_stress_scores AS
SELECT stress_score::INT AS stress_score, COUNT(*) AS responses
FROM core.employee_surveys
WHERE quarter = '2025-Q4'
GROUP BY 1;

-- Average Q4 stress by the employee's average weekly hours in Q4 2025
CREATE OR REPLACE VIEW analytics.vw_extra_workload_stress AS
WITH hours AS (
    SELECT employee_id, AVG(hours_worked) AS h
    FROM core.weekly_workload
    WHERE week_start >= '2025-10-01' AND week_start < '2026-01-01'
    GROUP BY employee_id
)
SELECT CASE WHEN h.h < 38 THEN '1. Under 38 h'
            WHEN h.h < 42 THEN '2. 38 to 42 h'
            WHEN h.h < 46 THEN '3. 42 to 46 h'
            ELSE '4. 46 h and more' END AS hours_band,
       ROUND(AVG(s.stress_score), 2) AS avg_stress,
       COUNT(*) AS employees
FROM hours h
JOIN core.employee_surveys s
  ON s.employee_id = h.employee_id AND s.quarter = '2025-Q4'
GROUP BY 1;