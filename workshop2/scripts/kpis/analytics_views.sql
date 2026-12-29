-- ============================================================
-- Workshop #02 - advanced analyses (steps 5, 6 and 7)
-- Run after Views.sql.
-- ============================================================

-- ------------------------------------------------------------ 5. Project overload and role pressure
CREATE OR REPLACE VIEW analytics.vw_kpi_project_load AS
SELECT department_name,
       CASE WHEN GROUPING(risk_level) = 1 THEN 'All employees' ELSE risk_level END AS risk_group,
       COUNT(*) AS employees,
       ROUND(AVG(projects), 2) AS avg_projects,
       ROUND(AVG(admin_lead_roles), 2) AS avg_admin_lead_roles,
       ROUND(AVG(project_role_stress_score), 2) AS avg_role_stress_score,
       ROUND(100.0 * COUNT(*) FILTER (WHERE projects >= 4 AND admin_lead_roles >= 1) / COUNT(*), 2) AS juggling_pct
FROM analytics.vw_employee_year
GROUP BY GROUPING SETS ((department_name), (department_name, risk_level));


-- ------------------------------------------------------------ 6. Protective factors
-- Only employees with the SAME heavy workload (the Workshop #01 hours rule), so
-- that the factor, not the number of hours, separates the two groups.
CREATE OR REPLACE VIEW analytics.vw_kpi_protective_factors AS
WITH heavy AS (
    SELECT department_name, risk_level, manager_support, satisfaction, avg_remote_days
    FROM analytics.vw_employee_year
    WHERE avg_hours > 48 OR max_hours > 58
),
factors AS (
    SELECT h.department_name, h.risk_level, f.factor, f.level, f.sort_order
    FROM heavy h
    CROSS JOIN LATERAL (VALUES
        ('Manager support', CASE WHEN h.manager_support >= 6 THEN 'High (6 or more)' ELSE 'Low (under 6)' END, 1),
        ('Satisfaction',    CASE WHEN h.satisfaction >= 6 THEN 'High (6 or more)' ELSE 'Low (under 6)' END, 2),
        ('Remote work',     CASE WHEN h.avg_remote_days >= 2 THEN 'High (2 days or more)' ELSE 'Low (under 2 days)' END, 3)
    ) AS f(factor, level, sort_order)
)
SELECT CASE WHEN GROUPING(department_name) = 1 THEN 'All company' ELSE department_name END AS department_name,
       factor, level, sort_order,
       COUNT(*) AS employees,
       COUNT(*) FILTER (WHERE risk_level = 'CRITICAL') AS critical_count,
       ROUND(100.0 * COUNT(*) FILTER (WHERE risk_level = 'CRITICAL') / COUNT(*), 2) AS critical_rate_pct
FROM factors
GROUP BY GROUPING SETS ((factor, level, sort_order), (department_name, factor, level, sort_order));


-- ------------------------------------------------------------ 7. Senior-to-junior domino risk
-- Index = (% of Seniors and Leads who left or are CRITICAL) x (Juniors per Senior/Lead)
CREATE OR REPLACE VIEW analytics.vw_kpi_domino_risk AS
WITH dept AS (
    SELECT department_name,
           COUNT(*) FILTER (WHERE seniority_level IN ('Senior', 'Lead')) AS seniors,
           COUNT(*) FILTER (WHERE seniority_level IN ('Senior', 'Lead')
                              AND (departed OR risk_level = 'CRITICAL')) AS seniors_burnout_or_left,
           COUNT(*) FILTER (WHERE seniority_level = 'Junior') AS juniors
    FROM analytics.vw_employee_year
    GROUP BY department_name
)
SELECT department_name, seniors, seniors_burnout_or_left, juniors,
       ROUND(100.0 * seniors_burnout_or_left / NULLIF(seniors, 0), 2) AS senior_risk_pct,
       ROUND(juniors::NUMERIC / NULLIF(seniors, 0), 2) AS juniors_per_senior,
       ROUND(100.0 * seniors_burnout_or_left / NULLIF(seniors, 0)
             * juniors / NULLIF(seniors, 0), 2) AS domino_risk_index,
       RANK() OVER (ORDER BY 100.0 * seniors_burnout_or_left / NULLIF(seniors, 0)
                             * juniors / NULLIF(seniors, 0) DESC) AS rank_domino
FROM dept;
