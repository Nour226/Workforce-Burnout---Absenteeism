-- ============================================================
-- Dashboard Analytics
-- Final calculations for the Streamlit dashboard.
--
-- Dependencies:
--   Views.sql
--   data_health_governance.sql
--   extra_views.sql
--   employee_profile_view.sql
-- ============================================================


-- ------------------------------------------------------------
-- 1. Workforce distribution with percentages
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_workforce AS
SELECT
    dimension,
    category,
    employee_count,
    ROUND(
        100.0 * employee_count
        / NULLIF(
            SUM(employee_count) OVER (PARTITION BY dimension), 0
        ),
        2
    ) AS percentage
FROM analytics.vw_workforce_distribution;


-- ------------------------------------------------------------
-- 2. Repeat absence frequency with percentages
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_repeat_absences AS
SELECT
    category,
    employee_count,
    sort_order,
    ROUND(
        100.0 * employee_count
        / NULLIF(SUM(employee_count) OVER (), 0),
        2
    ) AS percentage
FROM analytics.vw_kpi_repeat_absences
WHERE dimension = 'frequency';


-- ------------------------------------------------------------
-- 3. Stress vs manager support - statistical analysis
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_stress_stats AS
SELECT
    COUNT(*) AS surveyed_employees,
    ROUND(AVG(stress_score)::NUMERIC, 2) AS avg_stress,
    ROUND(
        CORR(manager_support_score, stress_score)::NUMERIC,
        4
    ) AS correlation,
    REGR_SLOPE(
        stress_score, manager_support_score
    ) AS regression_slope,
    REGR_INTERCEPT(
        stress_score, manager_support_score
    ) AS regression_intercept,
    MIN(manager_support_score) AS min_support,
    MAX(manager_support_score) AS max_support
FROM analytics.vw_kpi_stress_support;


-- ------------------------------------------------------------
-- 4. Stress vs manager support - bubble chart
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_stress_bubbles AS
SELECT
    manager_support_score,
    stress_score,
    COUNT(*) AS employees
FROM analytics.vw_kpi_stress_support
GROUP BY
    manager_support_score,
    stress_score;


-- ------------------------------------------------------------
-- 5. Pipeline health summary
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_pipeline AS
SELECT
    COALESCE(SUM(execution_count), 0) AS total_runs,

    COALESCE(
        SUM(execution_count) FILTER (WHERE status = 'SUCCESS'),
        0
    ) AS successful_runs,

    COALESCE(
        SUM(execution_count) FILTER (WHERE status = 'FAILED'),
        0
    ) AS failed_runs,

    ROUND(
        100.0 * SUM(execution_count)
            FILTER (WHERE status = 'SUCCESS')
        / NULLIF(SUM(execution_count), 0),
        2
    ) AS success_rate
FROM analytics.vw_data_health_pipeline_status;


-- ------------------------------------------------------------
-- 6. Quarantined rows by source
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_quarantine AS
SELECT
    source_table,
    SUM(rejected_rows) AS rejected_rows
FROM analytics.vw_data_health_quarantine
GROUP BY source_table;


-- ------------------------------------------------------------
-- 7. High-stress prevalence
-- High stress = score of 7 or more
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_high_stress AS
SELECT
    COALESCE(SUM(responses), 0) AS total_responses,

    COALESCE(
        SUM(responses) FILTER (WHERE stress_score >= 7),
        0
    ) AS high_stress_responses,

    ROUND(
        100.0 * SUM(responses)
            FILTER (WHERE stress_score >= 7)
        / NULLIF(SUM(responses), 0),
        2
    ) AS high_stress_percentage

FROM analytics.vw_extra_stress_scores;


-- ------------------------------------------------------------
-- 8. Employee workload classification
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_workload_groups AS
WITH classified AS (
    SELECT
        *,
        CASE
            WHEN overload_share <= 0.25 THEN 'Rarely'
            WHEN overload_share <= 0.50 THEN 'Sometimes'
            WHEN overload_share <= 0.75 THEN 'Often'
            ELSE 'Almost always'
        END AS workload_group,

        CASE
            WHEN overload_share <= 0.25 THEN 1
            WHEN overload_share <= 0.50 THEN 2
            WHEN overload_share <= 0.75 THEN 3
            ELSE 4
        END AS sort_order

    FROM analytics.vw_link_employee_profile
    WHERE overload_share IS NOT NULL
)
SELECT
    workload_group,
    sort_order,
    COUNT(*) AS employees,
    ROUND(AVG(stress)::NUMERIC, 2) AS avg_stress,
    ROUND(AVG(satisfaction)::NUMERIC, 2) AS avg_satisfaction,
    ROUND(AVG(unplanned)::NUMERIC, 2) AS avg_unplanned_absences
FROM classified
GROUP BY workload_group, sort_order;


-- ------------------------------------------------------------
-- 9. Unplanned absences by stress level
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_stress_groups AS
WITH classified AS (
    SELECT
        *,
        CASE
            WHEN stress <= 3 THEN '1 to 3'
            WHEN stress <= 5 THEN '3 to 5'
            WHEN stress <= 7 THEN '5 to 7'
            ELSE '7 to 10'
        END AS stress_group,

        CASE
            WHEN stress <= 3 THEN 1
            WHEN stress <= 5 THEN 2
            WHEN stress <= 7 THEN 3
            ELSE 4
        END AS sort_order

    FROM analytics.vw_link_employee_profile
    WHERE stress > 0 AND stress <= 10
)
SELECT
    stress_group,
    sort_order,
    COUNT(*) AS employees,
    ROUND(AVG(unplanned)::NUMERIC, 2) AS avg_unplanned_absences
FROM classified
GROUP BY stress_group, sort_order;


-- ------------------------------------------------------------
-- 10. Low satisfaction and manager support by department
-- Low score = 4 or less
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_department_risks AS
SELECT
    department_name,
    COUNT(*) AS employees,

    ROUND(
        100.0 * COUNT(*) FILTER (WHERE satisfaction <= 4)
        / NULLIF(COUNT(*), 0),
        2
    ) AS low_satisfaction_percentage,

    ROUND(
        100.0 * COUNT(*) FILTER (WHERE support <= 4)
        / NULLIF(COUNT(*), 0),
        2
    ) AS low_support_percentage

FROM analytics.vw_link_employee_profile
GROUP BY department_name;


CREATE OR REPLACE VIEW analytics.vw_dashboard_exceedance AS
SELECT *,
       100.0 - exceedance_percentage AS below_threshold_percentage
FROM analytics.vw_kpi_workload_exceedance;