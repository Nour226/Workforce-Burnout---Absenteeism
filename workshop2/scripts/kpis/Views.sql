CREATE SCHEMA IF NOT EXISTS analytics;

-- ------------------------------------------------------------
-- KPI 1: Total active employees
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_total_employees AS
SELECT
    COUNT(*)::BIGINT AS total_employees
FROM core.employees
WHERE is_active = TRUE;


-- ------------------------------------------------------------
-- KPI 2: Average weekly working hours
-- First calculate each active employee's average, then average
-- those employee-level averages so each employee has equal weight.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_avg_weekly_hours AS
WITH employee_averages AS (
    SELECT
        w.employee_id,
        AVG(w.hours_worked) AS avg_employee_hours
    FROM core.weekly_workload w
    JOIN core.employees e
        ON e.employee_id = w.employee_id
    WHERE e.is_active = TRUE
    GROUP BY w.employee_id
)
SELECT
    ROUND(AVG(avg_employee_hours), 2) AS avg_weekly_hours
FROM employee_averages;


-- ------------------------------------------------------------
-- KPI 3: Sustained workload overload
-- Uses the latest four distinct recorded week_start dates.
-- Employees must have a record for all four selected weeks.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_sustained_overload AS
WITH latest_weeks AS (
    SELECT DISTINCT week_start
    FROM core.weekly_workload
    ORDER BY week_start DESC
    LIMIT 4
),
employee_weekly_status AS (
    SELECT
        w.employee_id,
        w.week_start,
        CASE
            WHEN w.hours_worked >= e.contract_hours + 5 THEN 1
            ELSE 0
        END AS significant_overload
    FROM core.weekly_workload w
    JOIN core.employees e
        ON e.employee_id = w.employee_id
    JOIN latest_weeks lw
        ON lw.week_start = w.week_start
    WHERE e.is_active = TRUE
),
employee_summary AS (
    SELECT
        employee_id,
        COUNT(DISTINCT week_start) AS recorded_weeks,
        SUM(significant_overload) AS overloaded_weeks
    FROM employee_weekly_status
    GROUP BY employee_id
),
summary AS (
    SELECT
        COUNT(*) FILTER (
            WHERE recorded_weeks = 4
        ) AS employees_with_complete_data,
        COUNT(*) FILTER (
            WHERE recorded_weeks = 4
              AND overloaded_weeks = 4
        ) AS employees_with_sustained_overload
    FROM employee_summary
)
SELECT
    employees_with_complete_data,
    employees_with_sustained_overload,
    ROUND(
        100.0 * employees_with_sustained_overload
        / NULLIF(employees_with_complete_data, 0),
        2
    ) AS sustained_overload_percentage
FROM summary;


-- ------------------------------------------------------------
-- KPI 4: Workforce distribution by department and seniority
-- Active employees only.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_workforce_distribution AS
SELECT
    'department'::TEXT AS dimension,
    COALESCE(d.department_name, 'Unassigned') AS category,
    COUNT(*)::BIGINT AS employee_count
FROM core.employees e
LEFT JOIN core.departments d
    ON d.department_id = e.department_id
WHERE e.is_active = TRUE
GROUP BY d.department_name

UNION ALL

SELECT
    'seniority'::TEXT AS dimension,
    COALESCE(
        NULLIF(TRIM(e.seniority_level), ''),
        'Unknown'
    ) AS category,
    COUNT(*)::BIGINT AS employee_count
FROM core.employees e
WHERE e.is_active = TRUE
GROUP BY COALESCE(
    NULLIF(TRIM(e.seniority_level), ''),
    'Unknown'
);


-- ------------------------------------------------------------
-- KPI 5: Average overtime
-- Employee-level averages are calculated first so employees
-- with more weekly records do not receive extra weight.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_avg_overtime AS
WITH employee_overtime AS (
    SELECT
        w.employee_id,
        e.department_id,
        AVG(w.overtime_hours) AS avg_employee_overtime
    FROM core.weekly_workload w
    JOIN core.employees e
        ON e.employee_id = w.employee_id
    WHERE e.is_active = TRUE
    GROUP BY
        w.employee_id,
        e.department_id
)
SELECT
    'overall'::TEXT AS dimension,
    'Overall'::TEXT AS category,
    ROUND(AVG(avg_employee_overtime), 2) AS avg_overtime_hours,
    COUNT(*)::BIGINT AS employee_count
FROM employee_overtime

UNION ALL

SELECT
    'department'::TEXT AS dimension,
    d.department_name::TEXT AS category,
    ROUND(AVG(eo.avg_employee_overtime), 2) AS avg_overtime_hours,
    COUNT(*)::BIGINT AS employee_count
FROM employee_overtime eo
JOIN core.departments d
    ON d.department_id = eo.department_id
GROUP BY d.department_name;


-- ------------------------------------------------------------
-- KPI 6: Significant weekly workload exceedance
-- An exceedance is a weekly record with hours_worked at least
-- five hours above that employee's contractual weekly hours.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_workload_exceedance AS
SELECT
    'overall'::TEXT AS dimension,
    'Overall'::TEXT AS category,
    COUNT(*)::BIGINT AS total_records,
    COUNT(*) FILTER (
        WHERE w.hours_worked >= e.contract_hours + 5
    )::BIGINT AS exceedance_records,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE w.hours_worked >= e.contract_hours + 5
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS exceedance_percentage
FROM core.weekly_workload w
JOIN core.employees e
    ON e.employee_id = w.employee_id
WHERE e.is_active = TRUE

UNION ALL

SELECT
    'department'::TEXT AS dimension,
    d.department_name::TEXT AS category,
    COUNT(*)::BIGINT AS total_records,
    COUNT(*) FILTER (
        WHERE w.hours_worked >= e.contract_hours + 5
    )::BIGINT AS exceedance_records,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE w.hours_worked >= e.contract_hours + 5
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS exceedance_percentage
FROM core.weekly_workload w
JOIN core.employees e
    ON e.employee_id = w.employee_id
JOIN core.departments d
    ON d.department_id = e.department_id
WHERE e.is_active = TRUE
GROUP BY d.department_name;


-- ------------------------------------------------------------
-- KPI 7: Remote work intensity
-- Employee-level averages are calculated first.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_remote_work AS
WITH employee_remote AS (
    SELECT
        w.employee_id,
        e.department_id,
        AVG(w.remote_days) AS avg_employee_remote_days
    FROM core.weekly_workload w
    JOIN core.employees e
        ON e.employee_id = w.employee_id
    WHERE e.is_active = TRUE
    GROUP BY
        w.employee_id,
        e.department_id
)
SELECT
    'overall'::TEXT AS dimension,
    'Overall'::TEXT AS category,
    COUNT(*)::BIGINT AS employee_count,
    ROUND(AVG(avg_employee_remote_days), 2) AS avg_remote_days
FROM employee_remote

UNION ALL

SELECT
    'department'::TEXT AS dimension,
    d.department_name::TEXT AS category,
    COUNT(*)::BIGINT AS employee_count,
    ROUND(AVG(er.avg_employee_remote_days), 2) AS avg_remote_days
FROM employee_remote er
JOIN core.departments d
    ON d.department_id = er.department_id
GROUP BY d.department_name;


-- ------------------------------------------------------------
-- KPI 8: Unplanned absence reason distribution
-- Percentages are calculated within unplanned absence records.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_absence_reasons AS
SELECT
    COALESCE(
        NULLIF(TRIM(a.reason), ''),
        'Unknown'
    ) AS absence_reason,
    COUNT(*)::BIGINT AS absence_records,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS percentage,
    ROUND(SUM(a.duration_days), 2) AS total_absence_days
FROM core.absences a
WHERE a.absence_type = 'Unplanned'
GROUP BY COALESCE(
    NULLIF(TRIM(a.reason), ''),
    'Unknown'
);


-- ------------------------------------------------------------
-- KPI 9: Repeat unplanned absences
-- Numerator and denominator both use active employees.
-- No hard-coded employee population.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_repeat_absences AS
WITH active_population AS (
    SELECT COUNT(*)::BIGINT AS total_active_employees
    FROM core.employees
    WHERE is_active = TRUE
),
employee_absences AS (
    SELECT
        a.employee_id,
        COUNT(*) AS absence_events
    FROM core.absences a
    JOIN core.employees e
        ON e.employee_id = a.employee_id
    WHERE a.absence_type = 'Unplanned'
      AND e.is_active = TRUE
    GROUP BY a.employee_id
),
overall AS (
    SELECT
        COUNT(*)::BIGINT AS employees_with_absence,
        COUNT(*) FILTER (
            WHERE absence_events >= 2
        )::BIGINT AS repeat_employees,
        COUNT(*) FILTER (
            WHERE absence_events >= 3
        )::BIGINT AS employees_3plus
    FROM employee_absences
),
frequency AS (
    SELECT
        CASE
            WHEN absence_events >= 4 THEN '4+ events'
            ELSE absence_events::TEXT || ' event(s)'
        END AS category,
        CASE
            WHEN absence_events >= 4 THEN 4
            ELSE absence_events
        END AS sort_order,
        COUNT(*)::BIGINT AS employee_count
    FROM employee_absences
    GROUP BY 1, 2
)
SELECT
    'overall'::TEXT AS dimension,
    'Overall'::TEXT AS category,
    ap.total_active_employees,
    o.employees_with_absence,
    o.repeat_employees,
    o.employees_3plus,
    ROUND(
        100.0 * o.repeat_employees
        / NULLIF(ap.total_active_employees, 0),
        2
    ) AS repeat_absence_rate,
    NULL::BIGINT AS employee_count,
    NULL::INTEGER AS sort_order
FROM overall o
CROSS JOIN active_population ap

UNION ALL

SELECT
    'frequency'::TEXT AS dimension,
    f.category,
    NULL::BIGINT AS total_active_employees,
    NULL::BIGINT AS employees_with_absence,
    NULL::BIGINT AS repeat_employees,
    NULL::BIGINT AS employees_3plus,
    NULL::NUMERIC AS repeat_absence_rate,
    f.employee_count,
    f.sort_order
FROM frequency f;


-- ------------------------------------------------------------
-- KPI 10: Stress vs manager support
-- One row per active employee for Q4 2025, assuming the
-- validated survey data contains one Q4 response per employee.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_stress_support AS
SELECT
    s.employee_id,
    d.department_name,
    s.quarter,
    s.stress_score,
    s.manager_support_score,
    s.satisfaction_score
FROM core.employee_surveys s
JOIN core.employees e
    ON e.employee_id = s.employee_id
JOIN core.departments d
    ON d.department_id = e.department_id
WHERE s.quarter = '2025-Q4'
  AND e.is_active = TRUE;


-- ------------------------------------------------------------
-- KPI 11: Department wellbeing matrix - raw indicators
-- Cohort = active employees with BOTH Q4 survey data and
-- Q4 workload records. All indicators use this same cohort.
-- Q4 period: 2025-10-01 inclusive to 2026-01-01 exclusive.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_department_wellbeing AS
WITH q4_workload_employees AS (
    SELECT DISTINCT w.employee_id
    FROM core.weekly_workload w
    WHERE w.week_start >= DATE '2025-10-01'
      AND w.week_start < DATE '2026-01-01'
),
q4_survey_employees AS (
    SELECT DISTINCT s.employee_id
    FROM core.employee_surveys s
    WHERE s.quarter = '2025-Q4'
),
department_population AS (
    SELECT
        e.employee_id,
        e.department_id,
        d.department_name
    FROM core.employees e
    JOIN core.departments d
        ON d.department_id = e.department_id
    JOIN q4_workload_employees qw
        ON qw.employee_id = e.employee_id
    JOIN q4_survey_employees qs
        ON qs.employee_id = e.employee_id
    WHERE e.is_active = TRUE
),
population_summary AS (
    SELECT
        department_id,
        department_name,
        COUNT(*)::BIGINT AS employee_count
    FROM department_population
    GROUP BY department_id, department_name
),
survey_summary AS (
    SELECT
        p.department_id,
        AVG(s.stress_score) AS avg_stress,
        AVG(s.satisfaction_score) AS avg_satisfaction,
        AVG(s.manager_support_score) AS avg_manager_support,
        COUNT(DISTINCT s.employee_id)::BIGINT AS surveyed_employees
    FROM department_population p
    JOIN core.employee_surveys s
        ON s.employee_id = p.employee_id
       AND s.quarter = '2025-Q4'
    GROUP BY p.department_id
),
workload_summary AS (
    SELECT
        p.department_id,
        AVG(w.hours_worked) AS avg_weekly_hours,
        AVG(w.overtime_hours) AS avg_weekly_overtime,
        COUNT(DISTINCT w.employee_id)::BIGINT AS workload_employees
    FROM department_population p
    JOIN core.weekly_workload w
        ON w.employee_id = p.employee_id
       AND w.week_start >= DATE '2025-10-01'
       AND w.week_start < DATE '2026-01-01'
    GROUP BY p.department_id
),
absence_summary AS (
    SELECT
        p.department_id,
        COUNT(a.absence_id)::BIGINT AS unplanned_absence_events
    FROM department_population p
    LEFT JOIN core.absences a
        ON a.employee_id = p.employee_id
       AND a.absence_type = 'Unplanned'
       AND a.absence_date >= DATE '2025-10-01'
       AND a.absence_date < DATE '2026-01-01'
    GROUP BY p.department_id
)
SELECT
    p.department_name,
    p.employee_count,
    s.surveyed_employees,
    w.workload_employees,
    ROUND(s.avg_stress, 2) AS avg_stress,
    ROUND(s.avg_satisfaction, 2) AS avg_satisfaction,
    ROUND(s.avg_manager_support, 2) AS avg_manager_support,
    ROUND(w.avg_weekly_hours, 2) AS avg_weekly_hours,
    ROUND(w.avg_weekly_overtime, 2) AS avg_weekly_overtime,
    a.unplanned_absence_events,
    ROUND(
        100.0 * a.unplanned_absence_events
        / NULLIF(p.employee_count, 0),
        2
    ) AS unplanned_absences_per_100_employees
FROM population_summary p
JOIN survey_summary s
    ON s.department_id = p.department_id
JOIN workload_summary w
    ON w.department_id = p.department_id
JOIN absence_summary a
    ON a.department_id = p.department_id;


-- ------------------------------------------------------------
-- KPI 11 - optional S]QL Z-score view for the heatmap
-- Positive = relatively favorable after direction adjustment.
-- Negative = relatively unfavorable.
-- These are relative department comparisons, not risk scores.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_department_wellbeing_scores AS
WITH department_stats AS (
    SELECT
        AVG(avg_stress) AS mean_stress,
        STDDEV_POP(avg_stress) AS std_stress,
        AVG(avg_satisfaction) AS mean_satisfaction,
        STDDEV_POP(avg_satisfaction) AS std_satisfaction,
        AVG(avg_manager_support) AS mean_support,
        STDDEV_POP(avg_manager_support) AS std_support,
        AVG(avg_weekly_hours) AS mean_hours,
        STDDEV_POP(avg_weekly_hours) AS std_hours,
        AVG(avg_weekly_overtime) AS mean_overtime,
        STDDEV_POP(avg_weekly_overtime) AS std_overtime,
        AVG(unplanned_absences_per_100_employees) AS mean_absences,
        STDDEV_POP(unplanned_absences_per_100_employees) AS std_absences
    FROM analytics.vw_kpi_department_wellbeing
)
SELECT
    v.department_name,
    ROUND(
        ((s.mean_stress - v.avg_stress)
        / NULLIF(s.std_stress, 0))::NUMERIC, 2
    ) AS stress_score,
    ROUND(
        ((v.avg_satisfaction - s.mean_satisfaction)
        / NULLIF(s.std_satisfaction, 0))::NUMERIC, 2
    ) AS satisfaction_score,
    ROUND(
        ((v.avg_manager_support - s.mean_support)
        / NULLIF(s.std_support, 0))::NUMERIC, 2
    ) AS manager_support_score,
    ROUND(
        ((s.mean_hours - v.avg_weekly_hours)
        / NULLIF(s.std_hours, 0))::NUMERIC, 2
    ) AS weekly_hours_score,
    ROUND(
        ((s.mean_overtime - v.avg_weekly_overtime)
        / NULLIF(s.std_overtime, 0))::NUMERIC, 2
    ) AS overtime_score,
    ROUND(
        ((s.mean_absences - v.unplanned_absences_per_100_employees)
        / NULLIF(s.std_absences, 0))::NUMERIC, 2
    ) AS absence_score
FROM analytics.vw_kpi_department_wellbeing v
CROSS JOIN department_stats s;