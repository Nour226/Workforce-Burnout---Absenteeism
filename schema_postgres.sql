-- Workshop #02 - Reliable HR data pipeline / PostgreSQL target architecture
-- staging is intentionally permissive: KNIME validates and routes bad rows first.
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS governance;

CREATE TABLE IF NOT EXISTS staging.stg_employees (
    employee_id BIGINT, first_name TEXT, last_name TEXT, email TEXT,
    department_id INTEGER, department_raw_name TEXT, seniority_level TEXT,
    contract_hours NUMERIC, vacation_days_taken NUMERIC, is_active TEXT,
    termination_date TEXT, updated_at TEXT, batch_id TEXT
);
CREATE TABLE IF NOT EXISTS staging.stg_weekly_workload (
    workload_id TEXT, employee_id BIGINT, week_start TEXT, hours_worked NUMERIC,
    overtime_hours NUMERIC, remote_days NUMERIC, source_system TEXT,
    ingested_at TEXT, batch_id TEXT
);
CREATE TABLE IF NOT EXISTS staging.stg_absences (
    absence_id TEXT, employee_id BIGINT, absence_type TEXT, reason TEXT,
    absence_date TEXT, duration_days NUMERIC, medical_certificate TEXT,
    source_system TEXT, ingested_at TEXT, batch_id TEXT
);
CREATE TABLE IF NOT EXISTS staging.stg_employee_surveys (
    survey_id TEXT, employee_id BIGINT, quarter TEXT, stress_score NUMERIC,
    satisfaction_score NUMERIC, manager_support_score NUMERIC,
    submitted_at TEXT, batch_id TEXT
);

CREATE TABLE IF NOT EXISTS core.departments (
    department_id INTEGER PRIMARY KEY, department_name TEXT NOT NULL UNIQUE,
    cost_center TEXT, manager_name TEXT
);
CREATE TABLE IF NOT EXISTS core.employees (
    employee_id BIGINT PRIMARY KEY, department_id INTEGER NOT NULL REFERENCES core.departments(department_id),
    first_name TEXT NOT NULL, last_name TEXT NOT NULL, email TEXT,
    seniority_level TEXT CHECK (seniority_level IN ('Junior','Mid','Senior','Lead')),
    contract_hours NUMERIC CHECK (contract_hours IN (35,40)), vacation_days_taken NUMERIC CHECK (vacation_days_taken >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE, termination_date DATE, updated_at TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS core.weekly_workload (
    workload_id TEXT PRIMARY KEY, employee_id BIGINT NOT NULL REFERENCES core.employees(employee_id),
    week_start DATE NOT NULL, hours_worked NUMERIC NOT NULL CHECK (hours_worked BETWEEN 0 AND 168),
    overtime_hours NUMERIC CHECK (overtime_hours >= 0), remote_days NUMERIC CHECK (remote_days BETWEEN 0 AND 7),
    source_system TEXT, ingested_at TIMESTAMP, UNIQUE(employee_id, week_start)
);
CREATE TABLE IF NOT EXISTS core.absences (
    absence_id TEXT PRIMARY KEY, employee_id BIGINT NOT NULL REFERENCES core.employees(employee_id),
    absence_type TEXT NOT NULL CHECK (absence_type IN ('Planned','Unplanned')), reason TEXT,
    absence_date DATE NOT NULL, duration_days NUMERIC NOT NULL CHECK (duration_days > 0),
    medical_certificate TEXT CHECK (medical_certificate IN ('Yes','No')), source_system TEXT, ingested_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(employee_id, absence_date)
);
CREATE TABLE IF NOT EXISTS core.employee_surveys (
    survey_id TEXT PRIMARY KEY, employee_id BIGINT NOT NULL REFERENCES core.employees(employee_id), quarter TEXT NOT NULL,
    stress_score NUMERIC NOT NULL CHECK (stress_score BETWEEN 1 AND 10), satisfaction_score NUMERIC NOT NULL CHECK (satisfaction_score BETWEEN 1 AND 10),
    manager_support_score NUMERIC NOT NULL CHECK (manager_support_score BETWEEN 1 AND 10), submitted_at TIMESTAMP,
    UNIQUE(employee_id, quarter)
);
CREATE TABLE IF NOT EXISTS core.project_workload_summary (
    summary_id BIGSERIAL PRIMARY KEY, employee_id BIGINT NOT NULL REFERENCES core.employees(employee_id),
    project_code TEXT NOT NULL, task_category TEXT NOT NULL, period_start DATE NOT NULL,
    total_logged_hours NUMERIC NOT NULL CHECK (total_logged_hours >= 0), log_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE(employee_id, project_code, task_category, period_start)
);

CREATE INDEX IF NOT EXISTS ix_employees_department ON core.employees(department_id);
CREATE INDEX IF NOT EXISTS ix_workload_employee ON core.weekly_workload(employee_id);
CREATE INDEX IF NOT EXISTS ix_workload_week_start ON core.weekly_workload(week_start);
CREATE INDEX IF NOT EXISTS ix_absences_employee ON core.absences(employee_id);
CREATE INDEX IF NOT EXISTS ix_absences_date ON core.absences(absence_date);
CREATE INDEX IF NOT EXISTS ix_surveys_employee ON core.employee_surveys(employee_id);

CREATE TABLE IF NOT EXISTS governance.data_quality_quarantine (
    quarantine_id SERIAL PRIMARY KEY, source_table TEXT NOT NULL, raw_record_json JSONB NOT NULL,
    error_rule_code TEXT NOT NULL, error_description TEXT NOT NULL, detected_at TIMESTAMP DEFAULT NOW(), batch_id TEXT
);
CREATE TABLE IF NOT EXISTS governance.pipeline_execution_logs (
    run_id SERIAL PRIMARY KEY, pipeline_step TEXT NOT NULL, batch_name TEXT NOT NULL,
    rows_processed INTEGER DEFAULT 0, rows_inserted INTEGER DEFAULT 0, rows_updated INTEGER DEFAULT 0,
    rows_rejected INTEGER DEFAULT 0, status TEXT CHECK (status IN ('SUCCESS','FAILED')), executed_at TIMESTAMP DEFAULT NOW()
);
