-- ============================================================
-- BATCH 3 WEEK 54 : staging_w54 -> core (UPSERT corrections)
-- ============================================================

-- 1. UPSERT core.weekly_workload (conflit sur employee_id + week_start)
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
FROM staging.stg_weekly_workload_w54 w
INNER JOIN core.employees e
    ON e.employee_id = w.employee_id::bigint
ON CONFLICT (employee_id, week_start) DO UPDATE SET
    workload_id    = EXCLUDED.workload_id,
    hours_worked   = EXCLUDED.hours_worked,
    overtime_hours = EXCLUDED.overtime_hours,
    remote_days    = EXCLUDED.remote_days,
    source_system  = EXCLUDED.source_system,
    ingested_at    = NOW();
