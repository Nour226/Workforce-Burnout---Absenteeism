-- ============================================================
-- Workshop #02 - base KPI views
-- Same definitions and thresholds as Workshop #01 (workshop1/sql/scripts.sql):
--   overtime        = hours above 40 in a week
--   status          = > 8.5 h critical, > 5 h elevated, else normal
--   burnout risk    = CRITICAL : (avg hours > 48 OR peak week > 58) AND annual leave < 10 days
--                     WARNING  : avg hours 45 to 48 OR annual leave 10 to 15 days
--                     NORMAL   : otherwise
--   unplanned rate  = unplanned absence days / all absence days
-- Reference period: the 52 weeks of Workshop #01 (2025-01-06 to 2026-01-04).
-- Run first. The analytics schema only contains views, so it is rebuilt from scratch.
-- ============================================================
DROP SCHEMA IF EXISTS analytics CASCADE;
CREATE SCHEMA analytics;

CREATE VIEW analytics.vw_reference_period AS
SELECT DATE '2025-01-06' AS date_from, DATE '2026-01-05' AS date_to, 52 AS weeks;


-- One row per employee for the reference year: the base of almost every KPI.
CREATE VIEW analytics.vw_employee_year AS
WITH p AS (SELECT * FROM analytics.vw_reference_period),
work AS (
    SELECT w.employee_id,
           COUNT(*)                                  AS weeks_recorded,
           SUM(w.hours_worked)                       AS total_hours,
           SUM(GREATEST(w.hours_worked - 40, 0))     AS total_overtime,
           ROUND(AVG(w.hours_worked), 2)             AS avg_hours,
           MAX(w.hours_worked)                       AS max_hours,
           ROUND(AVG(w.remote_days), 2)              AS avg_remote_days
    FROM core.weekly_workload w, p
    WHERE w.week_start >= p.date_from AND w.week_start < p.date_to
    GROUP BY w.employee_id
),
absence AS (
    SELECT a.employee_id,
           SUM(a.duration_days) AS absence_days,
           COALESCE(SUM(a.duration_days) FILTER (WHERE a.absence_type = 'Unplanned'), 0) AS unplanned_days,
           COUNT(*) FILTER (WHERE a.absence_type = 'Unplanned') AS unplanned_events,
           COALESCE(SUM(a.duration_days) FILTER (WHERE a.absence_type = 'Planned'
                                                   AND a.reason = 'Annual Leave'), 0) AS leave_days
    FROM core.absences a, p
    WHERE a.absence_date >= p.date_from AND a.absence_date < p.date_to
    GROUP BY a.employee_id
),
survey AS (
    SELECT employee_id,
           ROUND(AVG(stress_score), 2)          AS stress,
           ROUND(AVG(satisfaction_score), 2)    AS satisfaction,
           ROUND(AVG(manager_support_score), 2) AS manager_support
    FROM core.employee_surveys
    WHERE quarter LIKE '2025-%'
    GROUP BY employee_id
),
project AS (
    SELECT employee_id,
           COUNT(DISTINCT project_code) AS projects,
           COUNT(DISTINCT project_code) FILTER (WHERE task_category IN ('ADMIN', 'LEAD')) AS admin_lead_roles
    FROM core.project_workload_summary
    GROUP BY employee_id
)
SELECT
    e.employee_id,
    e.first_name || ' ' || e.last_name AS full_name,
    d.department_name,
    e.seniority_level,
    (e.termination_date IS NOT NULL) AS departed,
    w.weeks_recorded, w.total_hours, w.total_overtime, w.avg_hours, w.max_hours, w.avg_remote_days,
    COALESCE(a.absence_days, 0)     AS absence_days,
    COALESCE(a.unplanned_days, 0)   AS unplanned_days,
    COALESCE(a.unplanned_events, 0) AS unplanned_events,
    COALESCE(a.leave_days, 0)       AS leave_days,
    s.stress, s.satisfaction, s.manager_support,
    COALESCE(pr.projects, 0)         AS projects,
    COALESCE(pr.admin_lead_roles, 0) AS admin_lead_roles,
    -- 0 to 10: one point per project plus 1.5 per Admin/Lead assignment, capped
    LEAST(10, COALESCE(pr.projects, 0) + 1.5 * COALESCE(pr.admin_lead_roles, 0)) AS project_role_stress_score,
    CASE
        WHEN (w.avg_hours > 48 OR w.max_hours > 58) AND COALESCE(a.leave_days, 0) < 10 THEN 'CRITICAL'
        WHEN (w.avg_hours BETWEEN 45 AND 48) OR COALESCE(a.leave_days, 0) BETWEEN 10 AND 15 THEN 'WARNING'
        ELSE 'NORMAL'
    END AS risk_level
FROM core.employees e
JOIN core.departments d ON d.department_id = e.department_id
JOIN work w             ON w.employee_id = e.employee_id
LEFT JOIN absence a     ON a.employee_id = e.employee_id
LEFT JOIN survey s      ON s.employee_id = e.employee_id
LEFT JOIN project pr    ON pr.employee_id = e.employee_id;


-- ------------------------------------------------------------ 1. Critical department
CREATE VIEW analytics.vw_kpi_overtime_department AS
WITH dept AS (
    SELECT department_name,
           COUNT(*) AS employees,
           SUM(total_overtime) / (COUNT(*) * 52) AS weekly_overtime,
           100.0 * SUM(total_overtime) / NULLIF(SUM(total_hours), 0) AS overtime_pct,
           SUM(total_hours) / NULLIF(SUM(weeks_recorded), 0) AS weekly_hours
    FROM analytics.vw_employee_year
    GROUP BY department_name
)
SELECT DENSE_RANK() OVER (ORDER BY weekly_overtime DESC) AS rank_overtime,
       department_name, employees,
       ROUND(weekly_overtime, 2) AS avg_weekly_overtime,
       ROUND(overtime_pct, 2)    AS overtime_pct_of_hours,
       ROUND(weekly_hours, 2)    AS avg_weekly_hours,
       CASE WHEN weekly_overtime > 8.5 THEN 'Critical'
            WHEN weekly_overtime > 5   THEN 'Elevated'
            ELSE 'Normal' END AS department_status
FROM dept;

CREATE VIEW analytics.vw_kpi_overtime_quarter AS
SELECT 'Q' || EXTRACT(QUARTER FROM w.week_start) AS quarter,
       y.department_name,
       ROUND(SUM(GREATEST(w.hours_worked - 40, 0)) / (COUNT(DISTINCT w.employee_id) * 13), 2) AS avg_weekly_overtime
FROM core.weekly_workload w
JOIN analytics.vw_employee_year y ON y.employee_id = w.employee_id
CROSS JOIN analytics.vw_reference_period p
WHERE w.week_start >= p.date_from AND w.week_start < p.date_to
GROUP BY 1, 2;


-- ------------------------------------------------------------ 2. Unplanned absence causes
CREATE VIEW analytics.vw_kpi_absence_reasons AS
WITH events AS (
    SELECT y.department_name, a.reason, a.duration_days
    FROM core.absences a
    JOIN analytics.vw_employee_year y ON y.employee_id = a.employee_id
    CROSS JOIN analytics.vw_reference_period p
    WHERE a.absence_type = 'Unplanned'
      AND a.absence_date >= p.date_from AND a.absence_date < p.date_to
),
grouped AS (
    SELECT CASE WHEN GROUPING(department_name) = 1 THEN 'All company' ELSE department_name END AS department_name,
           reason AS absence_reason,
           COUNT(*) AS absence_records,
           SUM(duration_days) AS total_absence_days
    FROM events
    GROUP BY GROUPING SETS ((department_name, reason), (reason))
)
SELECT department_name, absence_reason, absence_records, total_absence_days,
       ROUND(100.0 * absence_records / SUM(absence_records) OVER (PARTITION BY department_name), 2) AS percentage
FROM grouped;


-- ------------------------------------------------------------ 3. Unplanned absences by department
CREATE VIEW analytics.vw_kpi_unplanned_department AS
SELECT department_name,
       COUNT(*) AS employees,
       SUM(unplanned_events) AS unplanned_events,
       ROUND(SUM(unplanned_events)::NUMERIC / COUNT(*), 2) AS events_per_employee,
       ROUND(100.0 * SUM(unplanned_days) / NULLIF(SUM(absence_days), 0), 2) AS unplanned_rate_pct
FROM analytics.vw_employee_year
GROUP BY department_name;

CREATE VIEW analytics.vw_kpi_unplanned_weekday AS
SELECT EXTRACT(ISODOW FROM a.absence_date)::INT AS weekday,
       TO_CHAR(a.absence_date, 'Dy') AS day_name,
       COUNT(*) AS events,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percentage
FROM core.absences a
JOIN analytics.vw_employee_year y ON y.employee_id = a.employee_id
CROSS JOIN analytics.vw_reference_period p
WHERE a.absence_type = 'Unplanned'
  AND a.absence_date >= p.date_from AND a.absence_date < p.date_to
GROUP BY 1, 2;


-- ------------------------------------------------------------ 4. Burnout risk (as Workshop #01)
CREATE VIEW analytics.vw_kpi_burnout_department AS
SELECT department_name,
       COUNT(*) AS employees,
       COUNT(*) FILTER (WHERE risk_level = 'CRITICAL') AS critical_count,
       COUNT(*) FILTER (WHERE risk_level = 'WARNING')  AS warning_count,
       COUNT(*) FILTER (WHERE risk_level = 'NORMAL')   AS normal_count,
       ROUND(100.0 * COUNT(*) FILTER (WHERE risk_level = 'CRITICAL') / COUNT(*), 2) AS critical_rate_pct
FROM analytics.vw_employee_year
GROUP BY department_name;


-- ------------------------------------------------------------ Workforce and workload context
CREATE VIEW analytics.vw_kpi_total_employees AS
SELECT COUNT(*) AS total_employees FROM analytics.vw_employee_year;

CREATE VIEW analytics.vw_workforce_distribution AS
SELECT CASE WHEN GROUPING(department_name) = 0 THEN 'department' ELSE 'seniority' END AS dimension,
       COALESCE(department_name, seniority_level) AS category,
       COUNT(*) AS employee_count
FROM analytics.vw_employee_year
GROUP BY GROUPING SETS ((department_name), (seniority_level));

CREATE VIEW analytics.vw_kpi_avg_weekly_hours AS
SELECT ROUND(AVG(avg_hours), 2) AS avg_weekly_hours FROM analytics.vw_employee_year;

CREATE VIEW analytics.vw_kpi_avg_overtime AS
SELECT CASE WHEN GROUPING(department_name) = 1 THEN 'overall' ELSE 'department' END AS dimension,
       COALESCE(department_name, 'Overall') AS category,
       ROUND(SUM(total_overtime) / (COUNT(*) * 52), 2) AS avg_overtime_hours,
       COUNT(*) AS employee_count
FROM analytics.vw_employee_year
GROUP BY GROUPING SETS ((department_name), ());

CREATE VIEW analytics.vw_kpi_remote_work AS
SELECT department_name, ROUND(AVG(avg_remote_days), 2) AS avg_remote_days, COUNT(*) AS employee_count
FROM analytics.vw_employee_year
GROUP BY department_name;

-- Share of employee-weeks at 45 h or more (45 h = start of the Workshop #01 warning band)
CREATE VIEW analytics.vw_kpi_workload_exceedance AS
SELECT y.department_name,
       ROUND(100.0 * COUNT(*) FILTER (WHERE w.hours_worked >= 45) / COUNT(*), 2) AS exceedance_percentage
FROM core.weekly_workload w
JOIN analytics.vw_employee_year y ON y.employee_id = w.employee_id
CROSS JOIN analytics.vw_reference_period p
WHERE w.week_start >= p.date_from AND w.week_start < p.date_to
GROUP BY y.department_name;

-- Over 48 h (the Workshop #01 critical limit) in each of the last four weeks of the reference year
CREATE VIEW analytics.vw_kpi_sustained_overload AS
WITH ranked AS (
    SELECT w.employee_id, w.hours_worked,
           DENSE_RANK() OVER (ORDER BY w.week_start DESC) AS week_rank
    FROM core.weekly_workload w, analytics.vw_reference_period p
    WHERE w.week_start >= p.date_from AND w.week_start < p.date_to
),
last_four AS (
    SELECT employee_id, BOOL_AND(hours_worked > 48) AS overloaded
    FROM ranked
    WHERE week_rank <= 4
    GROUP BY employee_id
    HAVING COUNT(*) = 4
)
SELECT y.department_name,
       COUNT(*) AS employees,
       COUNT(*) FILTER (WHERE l.overloaded) AS overloaded_employees,
       ROUND(100.0 * COUNT(*) FILTER (WHERE l.overloaded) / COUNT(*), 2) AS overloaded_pct
FROM last_four l
JOIN analytics.vw_employee_year y ON y.employee_id = l.employee_id
GROUP BY y.department_name;

CREATE VIEW analytics.vw_kpi_repeat_absences AS
SELECT department_name,
       CASE WHEN unplanned_events < 10 THEN '0 to 9'
            WHEN unplanned_events < 20 THEN '10 to 19'
            WHEN unplanned_events < 30 THEN '20 to 29'
            ELSE '30 and more' END AS category,
       LEAST(unplanned_events / 10, 3) AS sort_order,
       COUNT(*) AS employee_count
FROM analytics.vw_employee_year
GROUP BY 1, 2, 3;


-- ------------------------------------------------------------ Wellbeing
CREATE VIEW analytics.vw_kpi_stress_support AS
SELECT employee_id, department_name, stress AS stress_score,
       manager_support AS manager_support_score, satisfaction AS satisfaction_score
FROM analytics.vw_employee_year
WHERE stress IS NOT NULL;

CREATE VIEW analytics.vw_kpi_department_wellbeing AS
SELECT department_name,
       COUNT(*) AS employee_count,
       ROUND(AVG(stress), 2)          AS avg_stress,
       ROUND(AVG(satisfaction), 2)    AS avg_satisfaction,
       ROUND(AVG(manager_support), 2) AS avg_manager_support,
       ROUND(100.0 * COUNT(*) FILTER (WHERE satisfaction <= 4) / COUNT(*), 2) AS low_satisfaction_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE manager_support <= 4) / COUNT(*), 2) AS low_support_pct
FROM analytics.vw_employee_year
GROUP BY department_name;

-- Relative position of each department (z-score, positive = better than average)
CREATE VIEW analytics.vw_kpi_department_wellbeing_scores AS
SELECT department_name,
       ROUND((AVG(avg_stress) OVER () - avg_stress) / NULLIF(STDDEV_POP(avg_stress) OVER (), 0), 2) AS stress_score,
       ROUND((avg_satisfaction - AVG(avg_satisfaction) OVER ()) / NULLIF(STDDEV_POP(avg_satisfaction) OVER (), 0), 2) AS satisfaction_score,
       ROUND((avg_manager_support - AVG(avg_manager_support) OVER ()) / NULLIF(STDDEV_POP(avg_manager_support) OVER (), 0), 2) AS manager_support_score
FROM analytics.vw_kpi_department_wellbeing;


-- ------------------------------------------------------------ Trends (all loaded weeks, incremental batches included)
CREATE VIEW analytics.vw_extra_weekly_hours AS
SELECT w.week_start, d.department_name, ROUND(AVG(w.hours_worked), 2) AS avg_hours
FROM core.weekly_workload w
JOIN core.employees e ON e.employee_id = w.employee_id
JOIN core.departments d ON d.department_id = e.department_id
GROUP BY w.week_start, d.department_name;

CREATE VIEW analytics.vw_extra_monthly_absence AS
SELECT DATE_TRUNC('month', absence_date)::DATE AS month, absence_type,
       COUNT(*) AS events, SUM(duration_days) AS days
FROM core.absences
GROUP BY 1, 2;

CREATE VIEW analytics.vw_extra_stress_scores AS
SELECT stress_score::INT AS stress_score, COUNT(*) AS responses
FROM core.employee_surveys
WHERE quarter = '2025-Q4'
GROUP BY 1;

CREATE VIEW analytics.vw_extra_workload_stress AS
SELECT CASE WHEN avg_hours < 45 THEN '1. Under 45 h'
            WHEN avg_hours <= 48 THEN '2. 45 to 48 h'
            ELSE '3. Over 48 h' END AS hours_band,
       ROUND(AVG(stress), 2) AS avg_stress,
       ROUND(AVG(satisfaction), 2) AS avg_satisfaction,
       COUNT(*) AS employees
FROM analytics.vw_employee_year
GROUP BY 1;
