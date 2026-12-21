-- ============================================================
-- BATCH 2 WEEK 53 : staging_w53 -> core (UPSERT)
-- ============================================================

-- 1. UPSERT core.employees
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
FROM staging.stg_employees_w53 s
LEFT JOIN core.departments d
    ON LOWER(TRIM(s.department_raw_name)) = LOWER(TRIM(d.department_name))
WHERE s.employee_id IS NOT NULL
ON CONFLICT (employee_id) DO UPDATE SET
    first_name          = EXCLUDED.first_name,
    last_name           = EXCLUDED.last_name,
    email               = EXCLUDED.email,
    department_id       = EXCLUDED.department_id,
    seniority_level     = EXCLUDED.seniority_level,
    contract_hours      = EXCLUDED.contract_hours,
    vacation_days_taken = EXCLUDED.vacation_days_taken,
    is_active           = EXCLUDED.is_active,
    termination_date    = EXCLUDED.termination_date,
    updated_at          = EXCLUDED.updated_at
WHERE EXCLUDED.updated_at >= core.employees.updated_at;

-- 2. INSERT core.absences (nouvelles absences S53)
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
    NOW()
FROM staging.stg_absences_w53 a
INNER JOIN core.employees e
    ON e.employee_id = a.employee_id::bigint
ON CONFLICT (absence_id) DO NOTHING;

-- 3. UPSERT core.weekly_workload (nouvelles lignes S53)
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
    NOW()
FROM staging.stg_weekly_workload_w53 w
INNER JOIN core.employees e
    ON e.employee_id = w.employee_id::bigint
ON CONFLICT (workload_id) DO UPDATE SET
    hours_worked   = EXCLUDED.hours_worked,
    overtime_hours = EXCLUDED.overtime_hours,
    remote_days    = EXCLUDED.remote_days,
    ingested_at    = NOW();