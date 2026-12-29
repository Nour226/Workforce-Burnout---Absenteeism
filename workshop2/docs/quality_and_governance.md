# Data Quality & Governance Documentation — HR Enterprise Pipeline

## 1. Purpose & Scope
This document defines the data quality rules, schema dictionary, and governance mechanisms across the end-to-end HR pipeline (`Raw Files` → `KNIME` → `PostgreSQL 16` → `Apache Airflow`).

It covers the three-schema architecture:
* **`staging`**: Raw/prepared landing zone populated by KNIME workflows (`absenteeism_project.knwf`).
* **`core`**: Normalized, deduplicated, analytics-ready tables.
* **`governance`**: Execution audit trail, error-tracking logs, and rejected-record quarantine.

---

## 2. Data Dictionary (`core` & `governance` Schemas)

### 2.1 `core.departments`
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `department_id` | `INTEGER / SERIAL` | **PK** | Unique identifier for each department. |
| `department_name` | `TEXT / VARCHAR` | `NOT NULL, UNIQUE` | Standardized department name (matched case-insensitively during load). |

### 2.2 `core.employees`
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `employee_id` | `BIGINT` | **PK** | Unique employee identifier. |
| `first_name` | `TEXT` | — | Employee first name. |
| `last_name` | `TEXT` | — | Employee last name. |
| `email` | `TEXT` | — | Employee email address (validated in KNIME via `DQ-07`). |
| `department_id` | `INTEGER` | **FK** → `core.departments` | Assigned department (defaults to `1` if raw name is unmatched). |
| `seniority_level` | `TEXT` | — | Employee seniority tier. |
| `contract_hours` | `NUMERIC` | — | Contracted weekly working hours. |
| `vacation_days_taken` | `NUMERIC` | — | Total vacation days used. |
| `is_active` | `BOOLEAN` | — | Active employment status flag. |
| `termination_date` | `DATE` | Nullable | Date of departure, parsed safely via `core.safe_to_date()`. |
| `updated_at` | `TIMESTAMP` | `NOT NULL` | Last record update timestamp (used for incremental UPSERT ordering). |

### 2.3 `core.weekly_workload`
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `workload_id` | `INTEGER / TEXT` | **PK** (or source ID) | Identifier for the workload record. |
| `employee_id` | `BIGINT` | **FK** → `core.employees`, **UNIQUE** with `week_start` | Employee linked to the weekly entry. |
| `week_start` | `DATE` | **UNIQUE** with `employee_id` | Start date of the reporting week. |
| `hours_worked` | `NUMERIC` | — | Total hours worked in the week (validated in KNIME: `0–168`). |
| `overtime_hours` | `NUMERIC` | — | Overtime hours logged in the week. |
| `remote_days` | `NUMERIC` | — | Number of remote workdays in the week. |
| `source_system` | `TEXT` | — | Originating batch/system identifier. |
| `ingested_at` | `TIMESTAMP` | `DEFAULT NOW()` | Timestamp when the record was inserted or updated in `core`. |

### 2.4 `core.absences`
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `absence_id` | `TEXT / BIGINT` | **PK** | Unique identifier for each absence event. |
| `employee_id` | `BIGINT` | **FK** → `core.employees` | Employee associated with the absence. |
| `absence_type` | `TEXT` | — | Category of absence (strictly `Planned` or `Unplanned`). |
| `reason` | `TEXT` | — | Stated reason for absence. |
| `absence_date` | `DATE` | — | Date of absence, parsed safely via `core.safe_to_date()`. |
| `duration_days` | `NUMERIC` | — | Duration of absence in days (`> 0`). |
| `medical_certificate` | `TEXT / BOOLEAN` | — | Indicator for whether a medical certificate was provided. |
| `source_system` | `TEXT` | — | Originating batch/system identifier. |
| `ingested_at` | `TIMESTAMP` | `DEFAULT NOW()` | Load timestamp in `core`. |

### 2.5 `core.employee_surveys`
Contains cleaned employee survey responses linked to `core.employees`, prepared via KNIME (scores validated between `1` and `10`) and loaded idempotently during Batch 1.

### 2.6 `core.project_workload_summary`
One row per employee, project and assignment role, built from the KNIME `GroupBy` of `project_timesheet_logs` (6,009 rows).
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `summary_id` | `BIGSERIAL` | **PK** | Row identifier. |
| `employee_id` | `BIGINT` | **FK** → `core.employees` | Employee on the project. |
| `project_code` | `TEXT` | `NOT NULL` | Project, for example `PRJ-112`. |
| `task_category` | `TEXT` | `NOT NULL` | Assignment role: `LEAD`, `ADMIN` or `MEMBER`. |
| `period_start` | `DATE` | `NOT NULL` | Start of the reference year. |
| `total_logged_hours` | `NUMERIC` | `>= 0` | Sum of validated logged hours. |
| `log_count` | `INTEGER` | `NOT NULL` | Set to 1 (aggregated row). |

### 2.7 `governance.pipeline_execution_logs`
| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `run_id` | `SERIAL / INTEGER` | **PK** | Auto-incremented execution log identifier. |
| `pipeline_step` | `TEXT` | `NOT NULL` | Name of the stored procedure executed (e.g., `sp_load_batch2_week53`). |
| `batch_name` | `TEXT` | `NOT NULL` | Logical batch identifier (`batch_1_initial`, `batch_2_week53`, `batch_3_week54`). |
| `rows_processed` | `INTEGER` | — | Total rows affected (inserted + updated). |
| `rows_inserted` | `INTEGER` | — | Count of newly inserted rows. |
| `rows_updated` | `INTEGER` | — | Count of existing rows updated in place. |
| `rows_rejected` | `INTEGER` | — | Count of rejected rows (tracked per step). |
| `status` | `TEXT` | `NOT NULL` | Execution outcome (`SUCCESS` or `FAILED`). |
| `executed_at` | `TIMESTAMP` | `DEFAULT NOW()` | Exact timestamp of the execution log entry. |

### 2.8 `governance.data_quality_quarantine`
Stores records rejected by KNIME `Rule-based Row Splitter` quality checks for traceability and root-cause analysis (**1,246 rejected rows** with the current data).

| Column | Data Type | Constraint | Description |
| :--- | :--- | :--- | :--- |
| `quarantine_id` | `SERIAL` | **PK** | Auto-incremented unique identifier for each quarantined record. |
| `source_table` | `TEXT` | `NOT NULL` | Name of the originating table (`employees`, `absences`, `weekly_workload`, `employee_surveys`, `project_timesheet_logs`). |
| `error_rule_code` | `TEXT` | `NOT NULL` | Code of the violated data quality rule (e.g., `DQ-07` to `DQ-11`). |
| `error_description` | `TEXT` | — | Human-readable explanation of why the record was rejected. |
| `raw_payload` (`record_data`) | `JSONB` | `NOT NULL` | Complete rejected row stored in flexible JSON format (*requires `stringtype=unspecified` in the KNIME JDBC PostgreSQL connector*). |
| `batch_id` | `TEXT` | `NOT NULL` | Logical batch identifier (`batch_1_initial`, `batch_2_week53`, `batch_3_week54`). |
| `quarantined_at` | `TIMESTAMP` | `DEFAULT NOW()` | Exact timestamp when the rejected record was logged into quarantine. |

---

## 3. Data Quality Rules & Enforcement

### 3.1 SQL & Database-Level Rules (`DQ-01` to `DQ-06`)

| Rule ID | Dimension | Rule Description | Where Enforced | Action Taken |
| :--- | :--- | :--- | :--- | :--- |
| **DQ-01** | Completeness | `employee_id` must not be `NULL` in employee, workload, or absence loads. | KNIME & SQL (`WHERE s.employee_id IS NOT NULL`) | Null-key rows are filtered out before entering `core`. |
| **DQ-02** | Validity (Dates) | Raw date/timestamp strings may arrive in inconsistent formats (`DD/MM/YYYY`, ISO) or be invalid/blank. | PL/pgSQL (`core.safe_to_date`, `core.safe_to_timestamp`) | Safely cast to `DATE`/`TIMESTAMP`; invalid strings return `NULL` instead of crashing the batch. |
| **DQ-03** | Uniqueness | No duplicate workload records allowed for the same `(employee_id, week_start)` pair. | PostgreSQL `UNIQUE` constraint + `DISTINCT ON` | Staging duplicates are collapsed prior to load; conflicts trigger `DO NOTHING` (Batch 1) or `DO UPDATE` (Batches 2–3). |
| **DQ-04** | Referential Integrity | Workload and absence records must reference an existing `employee_id` in `core.employees`. | SQL `INNER JOIN core.employees` + FK constraints | Orphan records without a matching employee are excluded. |
| **DQ-05** | Standardization | Department names are matched regardless of casing or leading/trailing spaces. | SQL (`LOWER(TRIM(...))`) | Unmatched department names default to `department_id = 1`. |
| **DQ-06** | Freshness / Ordering | Employee UPSERTs only overwrite existing records if the incoming `updated_at` is equal to or newer. | SQL (`WHERE EXCLUDED.updated_at >= core.employees.updated_at`) | Prevents stale batch data from overwriting newer attributes. |

### 3.2 KNIME Rule-based Row Splitter Checks (`DQ-07` to `DQ-11`)
These rules are enforced visually in KNIME prior to `staging` ingestion and route invalid rows to `governance.data_quality_quarantine` (1,246 rows with the current data; KNIME stores all of them with the code `DQ_RULE_FAILED`, so `DQ-07` to `DQ-11` are documentation labels):

| Rule ID | Dimension | Target Table | Rule Description | Where Enforced | Action Taken |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DQ-07** | Validity (Emails) | `employees` | Email address must match a valid email format. | KNIME (`Rule-based Row Splitter`) | Invalid rows routed to `governance.data_quality_quarantine` as `JSONB`. |
| **DQ-08** | Validity (Survey Scores) | `employee_surveys` | Survey scores must be between `1` and `10` (inclusive). | KNIME (`Rule-based Row Splitter`) | Out-of-range scores routed to quarantine. |
| **DQ-09** | Validity (Hours Worked) | `weekly_workload` | `hours_worked` must be between `0` and `168` hours per week. | KNIME (`Rule-based Row Splitter`) | Impossible weekly hours routed to quarantine. |
| **DQ-10** | Domain Validity (Absences) | `absences` | `absence_type` must be strictly in `{Planned, Unplanned}` and `duration_days > 0`. | KNIME (`Rule-based Row Splitter`) | Invalid categories or non-positive durations routed to quarantine. |
| **DQ-11** | Validity (Timesheet Logs) | `project_timesheet_logs` | `logged_hours` must be strictly greater than `0`. | KNIME (`Rule-based Row Splitter`) | Zero/negative timesheet entries routed to quarantine before `GroupBy` aggregation into `core.project_workload_summary`. |

---

## 4. Loading Strategy & Idempotency

| Batch | Procedure | Strategy | Conflict Behavior |
| :--- | :--- | :--- | :--- |
| **Batch 1 (Initial)** | `core.sp_load_batch1_initial()` | Full Initial Load | `DISTINCT ON` + `WHERE NOT EXISTS` / `ON CONFLICT DO NOTHING` (safe to re-run with `0` duplicates). |
| **Batch 2 (Week 53)** | `core.sp_load_batch2_week53()` | Incremental Load | `ON CONFLICT (employee_id)` / `(employee_id, week_start) DO UPDATE` for employees & workload; `ON CONFLICT DO NOTHING` for absences. |
| **Batch 3 (Week 54)** | `core.sp_load_batch3_week54()` | Correction UPSERT | `ON CONFLICT (employee_id, week_start) DO UPDATE` updates corrected hours, overtime, and remote days in place. |

---

## 5. Transaction Management & Audit Governance
* **Atomic Sub-Transactions:** Every stored procedure wraps its DML statements in a `BEGIN ... EXCEPTION WHEN OTHERS THEN ... END;` block.
* **Automatic Rollback:** If any SQL error occurs mid-load, PostgreSQL automatically rolls back the failed procedure's changes so `core` is never left in a partial/corrupted state.
* **Centralized Logging:** Both successful runs and failures call `governance.log_pipeline_run(...)` to record exact row metrics (`GET DIAGNOSTICS ... = ROW_COUNT`) and status (`SUCCESS` / `FAILED`) in `governance.pipeline_execution_logs`.
* **Quarantine Auditability:** Rejected rows from KNIME are never silently dropped; they are preserved intact as `JSONB` inside `governance.data_quality_quarantine` with rule code and batch context for remediation.
* **Error Diagnostics:** Failed executions emit a `RAISE NOTICE` containing PostgreSQL's `SQLERRM` for rapid debugging in pgAdmin and Airflow logs.

---

**Additional Volume Highlights:**
* **`core.project_workload_summary`:** 6,009 rows.
* **`governance.data_quality_quarantine`:** 1,246 rejected records (601 absences, 400 workload, 200 project logs, 40 surveys, 5 employees).
