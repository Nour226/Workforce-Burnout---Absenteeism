-- ============================================================
-- BATCH 1 INITIAL : staging -> core
-- ============================================================

-- 1. core.employees
INSERT INTO core.employees (
    employee_id,
    first_name,
    last_name,
    email,
    department_id,
    seniority_level,
    contract_hours,
    vacation_days_taken,
    is_active,
    termination_date,
    updated_at
)
SELECT
    s.employee_id::bigint,
    s.first_name,
    s.last_name,
    s.email,
    COALESCE(d.department_id, 1),
    s.seniority_level,
    s.contract_hours::numeric,
    s.vacation_days_taken::numeric,
    s.is_active::boolean,
    NULLIF(TRIM(s.termination_date::text), '')::date,
    CASE
        WHEN s.updated_at::text LIKE '__/__/____%'
            THEN TO_TIMESTAMP(s.updated_at::text, 'DD/MM/YYYY HH24:MI:SS')
        ELSE NULLIF(TRIM(s.updated_at::text), '')::timestamp
    END
FROM staging.stg_employees s
LEFT JOIN core.departments d
    ON LOWER(TRIM(s.department_raw_name)) = LOWER(TRIM(d.department_name))
WHERE s.employee_id IS NOT NULL
ON CONFLICT (employee_id) DO NOTHING;

-- 2. core.project_workload_summary
INSERT INTO core.project_workload_summary (
    employee_id,
    project_code,
    task_category,
    period_start,
    total_logged_hours,
    log_count
)
SELECT
    w.employee_id,
    COALESCE(w.source_system, 'GENERAL') AS project_code,
    'WORKLOAD' AS task_category,
    CASE
        WHEN w.week_start LIKE '__/__/____%'
            THEN TO_DATE(w.week_start, 'DD/MM/YYYY')
        ELSE NULLIF(TRIM(w.week_start), '')::date
    END AS period_start,
    SUM(w.hours_worked) AS total_logged_hours,
    COUNT(*)::int AS log_count
FROM staging.stg_weekly_workload w
INNER JOIN core.employees e
    ON e.employee_id = w.employee_id
WHERE w.week_start IS NOT NULL AND TRIM(w.week_start) <> ''
GROUP BY
    w.employee_id,
    COALESCE(w.source_system, 'GENERAL'),
    CASE
        WHEN w.week_start LIKE '__/__/____%'
            THEN TO_DATE(w.week_start, 'DD/MM/YYYY')
        ELSE NULLIF(TRIM(w.week_start), '')::date
    END
ON CONFLICT (employee_id, project_code, task_category, period_start) DO NOTHING;

-- 3. core.weekly_workload
INSERT INTO core.weekly_workload (
    workload_id,
    employee_id,
    week_start,
    hours_worked,
    overtime_hours,
    remote_days,
    source_system,
    ingested_at
)
SELECT
    w.workload_id,
    w.employee_id::bigint,
    CASE
        WHEN w.week_start::text LIKE '__/__/____%'
            THEN TO_DATE(w.week_start::text, 'DD/MM/YYYY')
        ELSE NULLIF(TRIM(w.week_start::text), '')::date
    END,
    w.hours_worked::numeric,
    w.overtime_hours::numeric,
    w.remote_days::numeric,
    w.source_system,
    CASE
        WHEN w.ingested_at::text LIKE '__/__/____%'
            THEN TO_TIMESTAMP(w.ingested_at::text, 'DD/MM/YYYY HH24:MI:SS')
        ELSE NULLIF(TRIM(w.ingested_at::text), '')::timestamp
    END
FROM staging.stg_weekly_workload w
INNER JOIN core.employees e
    ON e.employee_id = w.employee_id::bigint
ON CONFLICT (workload_id) DO NOTHING;

-- 4. core.absences
INSERT INTO core.absences (
    absence_id,
    employee_id,
    absence_type,
    reason,
    absence_date,
    duration_days,
    medical_certificate,
    source_system,
    ingested_at
)
SELECT
    a.absence_id,
    a.employee_id::bigint,
    a.absence_type,
    a.reason,
    CASE
        WHEN a.absence_date::text LIKE '__/__/____%'
            THEN TO_DATE(a.absence_date::text, 'DD/MM/YYYY')
        ELSE NULLIF(TRIM(a.absence_date::text), '')::date
    END,
    a.duration_days::numeric,
    a.medical_certificate,
    a.source_system,
    CASE
        WHEN a.ingested_at::text LIKE '__/__/____%'
            THEN TO_TIMESTAMP(a.ingested_at::text, 'DD/MM/YYYY HH24:MI:SS')
        ELSE NULLIF(TRIM(a.ingested_at::text), '')::timestamp
    END
FROM staging.stg_absences a
INNER JOIN core.employees e
    ON e.employee_id = a.employee_id::bigint
ON CONFLICT (absence_id) DO NOTHING;

-- 5. core.employee_surveys
INSERT INTO core.employee_surveys (
    survey_id,
    employee_id,
    quarter,
    stress_score,
    satisfaction_score,
    manager_support_score,
    submitted_at
)
SELECT
    s.survey_id,
    s.employee_id::bigint,
    s.quarter,
    s.stress_score::numeric,
    s.satisfaction_score::numeric,
    s.manager_support_score::numeric,
    CASE
        WHEN s.submitted_at::text LIKE '__/__/____%'
            THEN TO_TIMESTAMP(s.submitted_at::text, 'DD/MM/YYYY HH24:MI:SS')
        ELSE NULLIF(TRIM(s.submitted_at::text), '')::timestamp
    END
FROM staging.stg_employee_surveys s
INNER JOIN core.employees e
    ON e.employee_id = s.employee_id::bigint
ON CONFLICT (survey_id) DO NOTHING;