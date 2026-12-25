# Workshop #02 — Enterprise HR Data Pipeline (ELT)

An end-to-end, idempotent HR data engineering pipeline built with **KNIME**, **PostgreSQL 16**, and **Apache Airflow**.

---

## 1. What Is Already Completed 

### 1 Data Engineering & Quality (KNIME)
* Built **KNIME workflows** (`knime/absenteeism_project.knwf`) to ingest, clean, and transform raw HR data.
* Defined and enforced **data quality rules** (handling nulls, duplicates, and inconsistent date/text formats).
* Produced **Quality & Governance Documentation** (`docs/`), including the data dictionary and quality rules.
* Output clean **`staging`** tables ready for PostgreSQL loading.

> **Note : usage of `.knwf` file:** The workflow archive contains all nodes, filters, and transformation rules (reset before export to keep the file clean for GitHub), but does **not** store local CSV/Excel files or database passwords. After importing `absenteeism_project.knwf` into KNIME, update the files paths inside the Reader nodes to point to your local raw data files( you find them in raw_data folder) and enter your local PostgreSQL credentials in the DB Connector node.

### 2 Database & Loading Engineer (PostgreSQL 16)
* Designed and implemented the **3-schema architecture**:
  * `staging`: raw/prepared landing tables (`stg_employees`, `stg_weekly_workload`, `stg_absences`, `stg_employee_surveys`, plus `_w53` and `_w54` tables).
  * `core`: normalized target tables (`employees`, `departments`, `weekly_workload`, `project_workload_summary`, `absences`, `employee_surveys`) with primary keys, foreign keys, and `UNIQUE (employee_id, week_start)` constraints.
  * `governance`: `pipeline_execution_logs` table for automated auditing.
* Implemented **reference SQL loading scripts** (`01_load_batch1_core.sql`, `02_load_batch2_week53.sql`, `03_load_batch3_week54.sql`).
* Built **reusable, idempotent PL/pgSQL package** (`scripts/04_stored_procedures_and_logging.sql`), which replaces the three individual scripts during execution:
  * **Helper functions:** `core.safe_to_date(TEXT)` and `core.safe_to_timestamp(TEXT)` for safe date/timestamp parsing.
  * **Logging procedure:** `governance.log_pipeline_run(...)` to record row counts, status (`SUCCESS` / `FAILED`), and timestamps.
  * **Batch procedures:**
    * `core.sp_load_batch1_initial()` — deduplicated with `DISTINCT ON`, `WHERE NOT EXISTS`, and `ON CONFLICT DO NOTHING`.
    * `core.sp_load_batch2_week53()` — incremental UPSERT using `DISTINCT ON` and `ON CONFLICT (employee_id, week_start) DO UPDATE`.
    * `core.sp_load_batch3_week54()` — correction UPSERT using `DISTINCT ON` and `ON CONFLICT (employee_id, week_start) DO UPDATE`.
  * **Transaction safety:** `EXCEPTION WHEN OTHERS THEN` blocks automatically roll back failed sub-transactions, log `FAILED` in `governance.pipeline_execution_logs`, and emit `RAISE NOTICE` with `SQLERRM`.
* Validated all 3 procedures in pgAdmin (`evidence/`).

### 3 Architecture proposal diagram
---

## 2. Repository Structure

```text
workshop2/
├── README.md                                   # Project overview & handoff guide
├── docs/                                       # Data dictionary & quality/governance docs
├── knime/                                      # KNIME workflows (.knwf)
├── scripts/
│   ├── schema_postgres/                        # DDL scripts (schemas, tables, keys, constraints)
|   ├── scripts_laod_batches_only_sql/          #just to keep trace and for refrence , it is Sql only use 04_stored_procedures_and_logging.sql that contain all procedures and logging
│    ├── 01_load_batch1_core.sql                # Reference SQL: Batch 1 initial load 
│    ├── 02_load_batch2_week53.sql              # Reference SQL: Batch 2 incremental load
│    └── 03_load_batch3_week54.sql              # Reference SQL: Batch 3 corrections
│   └── 04_stored_procedures_and_logging.sql    # Complete PL/pgSQL functions, procedures & logging
├── Architecture_proposal_diagram.gif            #the architecture
├── evidence.md                                 # pgAdmin execution screenshots & logs , use them when you write the report 
└── airflow/dags/..                             # Target folder for Airflow DAGs , to be completed


Quick Setup (To Reproduce the Database)
Run the DDL script in scripts/schema_postgres/schema_postgres.sql on your PostgreSQL 16 database to create the staging, core, and governance schemas and tables.

Load the staging tables via the KNIME workflows in knime/.

Execute scripts/04_stored_procedures_and_logging.sql in full (F5 in pgAdmin) to create the functions, logging helper, and 3 stored procedures.

Call the procedures sequentially:

SQL
CALL core.sp_load_batch1_initial();
CALL core.sp_load_batch2_week53();
CALL core.sp_load_batch3_week54();


Verify the execution logs:

SQL
SELECT * FROM governance.pipeline_execution_logs ORDER BY executed_at DESC;


How to Continue? // you can find more details in the doc file in onglet'explication'
For Person 3 : Orchestration Engineer (Apache Airflow)
What you need from this repo:

The 3 stored procedures in scripts/04_stored_procedures_and_logging.sql:

CALL core.sp_load_batch1_initial();
CALL core.sp_load_batch2_week53();
CALL core.sp_load_batch3_week54();

The governance audit table: governance.pipeline_execution_logs.

The KNIME workflow files in knime/.

## 4. Pipeline Orchestration — Apache Airflow

Apache Airflow was integrated to orchestrate the execution of the three PostgreSQL batch-loading procedures.

- Implemented the DAG `hr_pipeline_dag.py` to coordinate the execution workflow.
    
- Configured sequential task dependencies to preserve batch execution order.
    
- Added a staging readiness verification task before starting the loading process.
    
- Integrated PostgreSQL stored procedure calls using `SQLExecuteQueryOperator`.
    
- Added an audit task to retrieve execution records from `governance.pipeline_execution_logs`.
    

**Main DAG tasks:**

1. `verify_staging_ready`
    
2. `load_batch1_initial`
    
3. `load_batch2_week53`
    
4. `load_batch3_week54`
    
5. `audit_pipeline_execution`
    

The local Airflow environment is configured through Docker Compose (`airflow/docker-compose.yaml`), using:

- Apache Airflow 3.4.1
    
- CeleryExecutor
    
- PostgreSQL for Airflow metadata
    
- Redis as the Celery message broker
    

**Important:** The Airflow metadata database is separate from the PostgreSQL HR project database. The HR database connection must be configured separately in Airflow.

## 5. Workforce Analytics Dashboard — Streamlit

Developed an interactive HR analytics dashboard using **Streamlit, Python, Pandas, Plotly, and PostgreSQL**.

The dashboard consumes dedicated SQL views from the `analytics` schema, separating analytical calculations from visualization logic.

### Implemented KPIs and Visualizations

|Analytical Area|KPI / Visualization|
|---|---|
|Workforce|Total Employees|
|Workforce Distribution|Employees by Department and Seniority|
|Workload|Average Weekly Working Hours|
|Workload|Sustained Overload Exposure|
|Overtime|Average Overtime Hours by Department|
|Workload|Workload Exceedance Rate|
|Remote Work|Average Remote Working Days|
|Absenteeism|Unplanned Absence Reasons|
|Absenteeism|Repeated Unplanned Absences|
|Employee Wellbeing|Stress vs. Manager Support|
|Department Wellbeing|Department Wellbeing Matrix (Heatmap)|

### Dashboard Features

- PostgreSQL integration through `psycopg2`.
    
- SQL analytics views for KPI calculations.
    
- Interactive Plotly visualizations.
    
- Department-level comparisons.
    
- Workforce, workload, absenteeism, and wellbeing analysis.
    
- Separate analytical sections for workforce insights and data health monitoring.
    

Dashboard implementation: `dashboard/app.py`

## 6. Analytics & Data Health Views

Created dedicated SQL views under `scripts/kpis/` to support dashboard analytics and monitoring.

### Analytics Views — `Views.sql`

The views provide aggregated information for workforce distribution, weekly workload, overtime, workload exceedance, absenteeism, remote work, stress, and department wellbeing.

### Data Health & Governance — `06_data_health_governance.sql`

Implemented monitoring views for:

- Rejected records grouped by source table, quality rule, and batch.
    
- Pipeline execution status and execution statistics.
    

These views support the dashboard's data health and governance monitoring section.

## 7. Updated Project Status

Workshop 02 now covers the complete workflow from raw HR data preparation to workforce analytics:

- KNIME-based data preparation.
    
- PostgreSQL staging and core database implementation.
    
- Idempotent batch-loading procedures and execution logging.
    
- Apache Airflow pipeline orchestration.
    
- SQL analytics views.
    
- Interactive Streamlit dashboard.
    
- Data quality and governance monitoring.