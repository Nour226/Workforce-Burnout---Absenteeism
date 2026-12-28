-- One row per employee for 2025: workload, survey answers and unplanned absences.
-- Run after Views.sql.
CREATE OR REPLACE VIEW analytics.vw_link_employee_profile AS
WITH work AS (
    SELECT w.employee_id,
           AVG((w.hours_worked >= e.contract_hours + 5)::INT) AS overload_share
    FROM core.weekly_workload w
    JOIN core.employees e ON e.employee_id = w.employee_id
    WHERE e.is_active AND w.week_start < DATE '2026-01-01'
    GROUP BY w.employee_id
), survey AS (
    SELECT employee_id,
           AVG(stress_score) AS stress,
           AVG(satisfaction_score) AS satisfaction,
           AVG(manager_support_score) AS support
    FROM core.employee_surveys
    GROUP BY employee_id
), absence AS (
    SELECT employee_id, COUNT(*) AS unplanned
    FROM core.absences
    WHERE absence_type = 'Unplanned' AND absence_date < DATE '2026-01-01'
    GROUP BY employee_id
)
SELECT w.employee_id, d.department_name, w.overload_share,
       s.stress, s.satisfaction, s.support,
       COALESCE(a.unplanned, 0) AS unplanned
FROM work w
JOIN survey s ON s.employee_id = w.employee_id
JOIN core.employees e ON e.employee_id = w.employee_id
JOIN core.departments d ON d.department_id = e.department_id
LEFT JOIN absence a ON a.employee_id = w.employee_id;