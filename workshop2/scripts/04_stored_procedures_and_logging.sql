-- ============================================================================
-- Functions, Stored Procedures, Transaction Management & Failure Logging
-- ============================================================================

-- 1. HELPER FUNCTIONS: Safe Date & Timestamp Parsing
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION core.safe_to_date(p_value TEXT)
RETURNS DATE
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_value IS NULL OR TRIM(p_value) = '' THEN
        RETURN NULL;
    END IF;
    IF p_value ~ '^\d{4}-\d{2}-\d{2}' THEN
        RETURN TO_DATE(SUBSTRING(p_value FROM 1 FOR 10), 'YYYY-MM-DD');
    ELSIF p_value ~ '^\d{2}/\d{2}/\d{4}' THEN
        RETURN TO_DATE(SUBSTRING(p_value FROM 1 FOR 10), 'DD/MM/YYYY');
    ELSIF p_value ~ '^\d{2}-\d{2}-\d{4}' THEN
        RETURN TO_DATE(SUBSTRING(p_value FROM 1 FOR 10), 'MM-DD-YYYY');
    END IF;
    RETURN NULL;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION core.safe_to_timestamp(p_value TEXT)
RETURNS TIMESTAMP
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_value IS NULL OR TRIM(p_value) = '' THEN
        RETURN NULL;
    ELSIF p_value LIKE '__/__/____%' THEN
        RETURN TO_TIMESTAMP(TRIM(p_value), 'DD/MM/YYYY HH24:MI:SS');
    ELSE
        RETURN TRIM(p_value)::TIMESTAMP;
    END IF;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$;


-- 2. LOGGING HELPER PROCEDURE
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE governance.log_pipeline_run(
    p_step           TEXT,
    p_batch_name     TEXT,
    p_rows_processed INTEGER,
    p_rows_inserted  INTEGER,
    p_rows_updated   INTEGER,
    p_rows_rejected  INTEGER,
    p_status         TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO governance.pipeline_execution_logs (
        pipeline_step, batch_name, rows_processed,
        rows_inserted, rows_updated, rows_rejected, status, executed_at
    ) VALUES (
        p_step, p_batch_name, p_rows_processed,
        p_rows_inserted, p_rows_updated, p_rows_rejected, p_status, NOW()
    );
END;
$$;


-- 3. STORED PROCEDURE: Batch 1 Initial Load (staging -> core)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE core.sp_load_batch1_initial()
LANGUAGE plpgsql
AS $$
DECLARE
    v_emp_count      INTEGER := 0;
    v_summary_count  INTEGER := 0;
    v_workload_count INTEGER := 0;
    v_absence_count  INTEGER := 0;
    v_survey_count   INTEGER := 0;
    v_total_inserted INTEGER := 0;
BEGIN
    -- 3.1 Employees (with normalized department matching: R&D <-> RnD, IT_INFRA <-> IT & Infrastructure)
    INSERT INTO core.employees (
        employee_id, first_name, last_name, email, department_id,
        seniority_level, contract_hours, vacation_days_taken,
        is_active, termination_date, updated_at
    )
    SELECT
        s.employee_id::BIGINT,
        s.first_name,
        s.last_name,
        s.email,
        COALESCE(d.department_id, 1),
        s.seniority_level,
        s.contract_hours::NUMERIC,
        s.vacation_days_taken::NUMERIC,
        s.is_active::BOOLEAN,
        core.safe_to_date(s.termination_date::TEXT),
        COALESCE(core.safe_to_timestamp(s.updated_at::TEXT), NOW())
    FROM staging.stg_employees s
    LEFT JOIN core.departments d
        ON REPLACE(REPLACE(LOWER(TRIM(s.department_raw_name)), '&', 'n'), '_', ' ')
         = REPLACE(REPLACE(LOWER(TRIM(d.department_name)), '&', 'n'), '_', ' ')
        OR (UPPER(TRIM(s.department_raw_name)) = 'IT_INFRA' AND LOWER(TRIM(d.department_name)) = 'it & infrastructure')
    WHERE s.employee_id IS NOT NULL
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_emp_count = ROW_COUNT;

    -- 3.2 Project assignments, from the project timesheet logs prepared by KNIME.
    -- KNIME groups the logs by (employee, project code). The code ends with the
    -- assignment role (PRJ-112-LEAD / -ADMIN / -MEMBER), stored in task_category.
    -- to_jsonb() keeps this independent of the exact column names KNIME created.
    INSERT INTO core.project_workload_summary (
        employee_id, project_code, task_category,
        period_start, total_logged_hours, log_count
    )
    SELECT
        x.employee_id,
        SPLIT_PART(x.code, '-', 1) || '-' || SPLIT_PART(x.code, '-', 2),
        COALESCE(NULLIF(SPLIT_PART(x.code, '-', 3), ''), 'MEMBER'),
        DATE '2025-01-06',
        SUM(x.hours),
        1
    FROM (
        SELECT
            (j.row ->> 'employee_id')::BIGINT AS employee_id,
            COALESCE(j.row ->> 'project_codes', j.row ->> 'project_code') AS code,
            COALESCE(j.row ->> 'Sum(logged_hours)', j.row ->> 'total_logged_hours')::NUMERIC AS hours
        FROM (SELECT to_jsonb(s) AS row FROM staging.stg_project_workload_summary s) j
    ) x
    INNER JOIN core.employees e ON e.employee_id = x.employee_id
    GROUP BY 1, 2, 3
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_summary_count = ROW_COUNT;

    -- 3.3 Weekly Workload (deduplicated + ignores existing rows)
    INSERT INTO core.weekly_workload (
        workload_id, employee_id, week_start, hours_worked,
        overtime_hours, remote_days, source_system, ingested_at
    )
    SELECT DISTINCT ON (w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT))
        w.workload_id,
        w.employee_id::BIGINT,
        core.safe_to_date(w.week_start::TEXT),
        w.hours_worked::NUMERIC,
        w.overtime_hours::NUMERIC,
        w.remote_days::NUMERIC,
        w.source_system,
        COALESCE(core.safe_to_timestamp(w.ingested_at::TEXT), NOW())
    FROM staging.stg_weekly_workload w
    INNER JOIN core.employees e ON e.employee_id = w.employee_id::BIGINT
    WHERE core.safe_to_date(w.week_start::TEXT) IS NOT NULL
      AND NOT EXISTS (
        SELECT 1 FROM core.weekly_workload existing
        WHERE existing.employee_id = w.employee_id::BIGINT
          AND existing.week_start = core.safe_to_date(w.week_start::TEXT)
    )
    ORDER BY w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT), w.workload_id
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_workload_count = ROW_COUNT;

    -- 3.4 Absences
    INSERT INTO core.absences (
        absence_id, employee_id, absence_type, reason, absence_date,
        duration_days, medical_certificate, source_system, ingested_at
    )
    SELECT
        a.absence_id,
        a.employee_id::BIGINT,
        a.absence_type,
        a.reason,
        core.safe_to_date(a.absence_date::TEXT),
        a.duration_days::NUMERIC,
        a.medical_certificate,
        a.source_system,
        COALESCE(core.safe_to_timestamp(a.ingested_at::TEXT), NOW())
    FROM staging.stg_absences a
    INNER JOIN core.employees e ON e.employee_id = a.employee_id::BIGINT
    WHERE core.safe_to_date(a.absence_date::TEXT) IS NOT NULL
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_absence_count = ROW_COUNT;

    -- 3.5 Employee Surveys
    INSERT INTO core.employee_surveys (
        survey_id, employee_id, quarter, stress_score,
        satisfaction_score, manager_support_score, submitted_at
    )
    SELECT
        s.survey_id,
        s.employee_id::BIGINT,
        s.quarter,
        s.stress_score::NUMERIC,
        s.satisfaction_score::NUMERIC,
        s.manager_support_score::NUMERIC,
        core.safe_to_timestamp(s.submitted_at::TEXT)
    FROM staging.stg_employee_surveys s
    INNER JOIN core.employees e ON e.employee_id = s.employee_id::BIGINT
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_survey_count = ROW_COUNT;

    v_total_inserted := v_emp_count + v_summary_count + v_workload_count
                        + v_absence_count + v_survey_count;

    CALL governance.log_pipeline_run(
        'sp_load_batch1_initial', 'batch_1_initial',
        v_total_inserted, v_total_inserted, 0, 0, 'SUCCESS'
    );

EXCEPTION WHEN OTHERS THEN
    CALL governance.log_pipeline_run(
        'sp_load_batch1_initial', 'batch_1_initial',
        0, 0, 0, 0, 'FAILED'
    );
    RAISE NOTICE 'Batch 1 FAILED and rolled back: %', SQLERRM;
END;
$$;


-- ============================================================================
-- BATCH 2 : Week 53 Incremental
-- ============================================================================
CREATE OR REPLACE PROCEDURE core.sp_load_batch2_week53()
LANGUAGE plpgsql
AS $$
DECLARE
    v_emp_affected      INTEGER := 0;
    v_abs_inserted      INTEGER := 0;
    v_workload_affected INTEGER := 0;
    v_total_affected    INTEGER := 0;
BEGIN
    -- 4.1 UPSERT Employees (dédoublonné par employee_id + normalized department join)
    INSERT INTO core.employees (
        employee_id, first_name, last_name, email, department_id,
        seniority_level, contract_hours, vacation_days_taken,
        is_active, termination_date, updated_at
    )
    SELECT DISTINCT ON (s.employee_id::BIGINT)
        s.employee_id::BIGINT,
        s.first_name,
        s.last_name,
        s.email,
        COALESCE(d.department_id, 1),
        s.seniority_level,
        s.contract_hours::NUMERIC,
        s.vacation_days_taken::NUMERIC,
        s.is_active::BOOLEAN,
        core.safe_to_date(s.termination_date::TEXT),
        COALESCE(core.safe_to_timestamp(s.updated_at::TEXT), NOW())
    FROM staging.stg_employees_w53 s
    LEFT JOIN core.departments d
        ON REPLACE(REPLACE(LOWER(TRIM(s.department_raw_name)), '&', 'n'), '_', ' ')
         = REPLACE(REPLACE(LOWER(TRIM(d.department_name)), '&', 'n'), '_', ' ')
        OR (UPPER(TRIM(s.department_raw_name)) = 'IT_INFRA' AND LOWER(TRIM(d.department_name)) = 'it & infrastructure')
    WHERE s.employee_id IS NOT NULL
    ORDER BY s.employee_id::BIGINT, COALESCE(core.safe_to_timestamp(s.updated_at::TEXT), NOW()) DESC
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
    GET DIAGNOSTICS v_emp_affected = ROW_COUNT;

    -- 4.2 INSERT Absences (Week 53)
    INSERT INTO core.absences (
        absence_id, employee_id, absence_type, reason, absence_date,
        duration_days, medical_certificate, source_system, ingested_at
    )
    SELECT
        a.absence_id,
        a.employee_id::BIGINT,
        a.absence_type,
        a.reason,
        core.safe_to_date(a.absence_date::TEXT),
        a.duration_days::NUMERIC,
        a.medical_certificate,
        a.source_system,
        NOW()
    FROM staging.stg_absences_w53 a
    INNER JOIN core.employees e ON e.employee_id = a.employee_id::BIGINT
    WHERE core.safe_to_date(a.absence_date::TEXT) IS NOT NULL
    ON CONFLICT DO NOTHING;
    GET DIAGNOSTICS v_abs_inserted = ROW_COUNT;

    -- 4.3 UPSERT Weekly Workload (Week 53 - dédoublonné sur employee_id, week_start)
    INSERT INTO core.weekly_workload (
        workload_id, employee_id, week_start, hours_worked,
        overtime_hours, remote_days, source_system, ingested_at
    )
    SELECT DISTINCT ON (w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT))
        w.workload_id,
        w.employee_id::BIGINT,
        core.safe_to_date(w.week_start::TEXT),
        w.hours_worked::NUMERIC,
        w.overtime_hours::NUMERIC,
        w.remote_days::NUMERIC,
        w.source_system,
        NOW()
    FROM staging.stg_weekly_workload_w53 w
    INNER JOIN core.employees e ON e.employee_id = w.employee_id::BIGINT
    WHERE core.safe_to_date(w.week_start::TEXT) IS NOT NULL
    ORDER BY w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT), w.workload_id DESC
    ON CONFLICT (employee_id, week_start) DO UPDATE SET
        hours_worked   = EXCLUDED.hours_worked,
        overtime_hours = EXCLUDED.overtime_hours,
        remote_days    = EXCLUDED.remote_days,
        ingested_at    = NOW();
    GET DIAGNOSTICS v_workload_affected = ROW_COUNT;

    v_total_affected := v_emp_affected + v_abs_inserted + v_workload_affected;

    CALL governance.log_pipeline_run(
        'sp_load_batch2_week53', 'batch_2_week53',
        v_total_affected, v_abs_inserted, v_emp_affected + v_workload_affected, 0, 'SUCCESS'
    );

EXCEPTION WHEN OTHERS THEN
    CALL governance.log_pipeline_run(
        'sp_load_batch2_week53', 'batch_2_week53',
        0, 0, 0, 0, 'FAILED'
    );
    RAISE NOTICE 'Batch 2 (W53) FAILED and rolled back: %', SQLERRM;
END;
$$;


-- ============================================================================
-- BATCH 3 : Week 54 Corrections (Version blindée)
-- ============================================================================
CREATE OR REPLACE PROCEDURE core.sp_load_batch3_week54()
LANGUAGE plpgsql
AS $$
DECLARE
    v_workload_affected INTEGER := 0;
BEGIN
    INSERT INTO core.weekly_workload (
        workload_id, employee_id, week_start, hours_worked,
        overtime_hours, remote_days, source_system, ingested_at
    )
    SELECT DISTINCT ON (w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT))
        w.workload_id,
        w.employee_id::BIGINT,
        core.safe_to_date(w.week_start::TEXT),
        w.hours_worked::NUMERIC,
        w.overtime_hours::NUMERIC,
        w.remote_days::NUMERIC,
        w.source_system,
        NOW()
    FROM staging.stg_weekly_workload_w54 w
    INNER JOIN core.employees e ON e.employee_id = w.employee_id::BIGINT
    WHERE core.safe_to_date(w.week_start::TEXT) IS NOT NULL
    ORDER BY w.employee_id::BIGINT, core.safe_to_date(w.week_start::TEXT), w.workload_id DESC
    ON CONFLICT (employee_id, week_start) DO UPDATE SET
        hours_worked   = EXCLUDED.hours_worked,
        overtime_hours = EXCLUDED.overtime_hours,
        remote_days    = EXCLUDED.remote_days,
        source_system  = EXCLUDED.source_system,
        ingested_at    = NOW();
    GET DIAGNOSTICS v_workload_affected = ROW_COUNT;

    CALL governance.log_pipeline_run(
        'sp_load_batch3_week54', 'batch_3_week54',
        v_workload_affected, 0, v_workload_affected, 0, 'SUCCESS'
    );

EXCEPTION WHEN OTHERS THEN
    CALL governance.log_pipeline_run(
        'sp_load_batch3_week54', 'batch_3_week54',
        0, 0, 0, 0, 'FAILED'
    );
    RAISE NOTICE 'Batch 3 (W54) FAILED and rolled back: %', SQLERRM;
END;
$$;


-- ============================================================================
-- FIX EXISTING DATA: Correct R&D and IT_INFRA employees 
-- ============================================================================
UPDATE core.employees e
SET department_id = d.department_id
FROM staging.stg_employees s
JOIN core.departments d
    ON REPLACE(REPLACE(LOWER(TRIM(s.department_raw_name)), '&', 'n'), '_', ' ')
     = REPLACE(REPLACE(LOWER(TRIM(d.department_name)), '&', 'n'), '_', ' ')
    OR (UPPER(TRIM(s.department_raw_name)) = 'IT_INFRA' AND LOWER(TRIM(d.department_name)) = 'it & infrastructure')
WHERE e.employee_id = s.employee_id::BIGINT
  AND e.department_id = 1
  AND d.department_id <> 1;


-- Remove rows written by the previous version (weekly workload stored as "projects")
DELETE FROM core.project_workload_summary WHERE task_category = 'WORKLOAD';


-- ============================================================================
-- EXECUTE & VERIFY
-- ============================================================================
-- Standardize the department label
UPDATE core.departments
SET department_name = 'R&D'
WHERE department_name = 'RnD';

CALL core.sp_load_batch1_initial();
CALL core.sp_load_batch2_week53();
CALL core.sp_load_batch3_week54();

SELECT *
FROM governance.pipeline_execution_logs
ORDER BY executed_at DESC
LIMIT 5;