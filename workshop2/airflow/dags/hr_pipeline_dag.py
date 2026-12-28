
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.providers.standard.operators.python import PythonOperator


# ============================================================
# 1. DEFAULT ARGUMENTS
# ============================================================

default_args = {
    "owner": "hr_data_engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "email_on_failure": False,
}


# ============================================================
# 2. EXECUTE AND VALIDATE A BATCH
# ============================================================

def execute_and_validate_batch(procedure_name, batch_name):

    hook = PostgresHook(
        postgres_conn_id="workshop2_DB_conn"
    )

    # Step 1: Get the last run_id before execution
    previous_run_id = hook.get_first(
        """
        SELECT COALESCE(MAX(run_id), 0)
        FROM governance.pipeline_execution_logs
        WHERE batch_name = %s;
        """,
        parameters=(batch_name,)
    )[0]

    # Step 2: Execute the stored procedure
    hook.run(
        f"CALL core.{procedure_name}();"
    )

    # Step 3: Retrieve the new execution log
    current_run = hook.get_first(
        """
        SELECT run_id, status
        FROM governance.pipeline_execution_logs
        WHERE batch_name = %s
          AND run_id > %s
        ORDER BY run_id DESC
        LIMIT 1;
        """,
        parameters=(batch_name, previous_run_id)
    )

    # Step 4: Check whether a new log exists
    if current_run is None:
        raise Exception(
            f"No new execution log found for {batch_name}."
        )

    run_id, status = current_run

    # Step 5: Validate the execution status
    if status != "SUCCESS":
        raise Exception(
            f"{batch_name} failed. "
            f"Run ID: {run_id}, Status: {status}"
        )

    print(
        f"{batch_name} completed successfully. "
        f"Run ID: {run_id}"
    )


# ============================================================
# 3. VALIDATE ANALYTICS VIEWS
# ============================================================

def validate_analytics_views():

    hook = PostgresHook(
        postgres_conn_id="workshop2_DB_conn"
    )

    analytics_views = [
        "vw_data_health_pipeline_status",
        "vw_data_health_quarantine",
        "vw_extra_monthly_absence",
        "vw_extra_stress_scores",
        "vw_extra_weekly_hours",
        "vw_extra_workload_stress",
        "vw_kpi_absence_reasons",
        "vw_kpi_avg_overtime",
        "vw_kpi_avg_weekly_hours",
        "vw_kpi_department_wellbeing",
        "vw_kpi_department_wellbeing_scores",
        "vw_kpi_remote_work",
        "vw_kpi_repeat_absences",
        "vw_kpi_stress_support",
        "vw_kpi_sustained_overload",
        "vw_kpi_total_employees",
        "vw_kpi_workload_exceedance",
        "vw_workforce_distribution",
    ]

    print("Starting Analytics views validation...")

    validated_count = 0

    for view_name in analytics_views:

        # Check that the view exists
        view_exists = hook.get_first(
            """
            SELECT to_regclass(%s);
            """,
            parameters=(f"analytics.{view_name}",)
        )[0]

        if view_exists is None:
            raise Exception(
                f"Analytics view does not exist: {view_name}"
            )

        # Execute a lightweight query to validate the view
        hook.get_first(
            f"""
            SELECT 1
            FROM analytics.{view_name}
            LIMIT 1;
            """
        )

        validated_count += 1

        print(f"[OK] analytics.{view_name}")

    if validated_count != len(analytics_views):
        raise Exception(
            "Analytics validation incomplete."
        )

    print(
        f"Analytics validation completed successfully: "
        f"{validated_count}/{len(analytics_views)} views."
    )


# ============================================================
# 4. GOVERNANCE AUDIT
# ============================================================

def audit_pipeline_logs_and_quarantine():

    hook = PostgresHook(
        postgres_conn_id="workshop2_DB_conn"
    )

    expected_batches = [
        "batch_1_initial",
        "batch_2_week53",
        "batch_3_week54",
    ]

    print("=" * 60)
    print("GOVERNANCE AUDIT STARTED")
    print("=" * 60)

    # --------------------------------------------------------
    # A. AUDIT THE LATEST EXECUTION OF EACH BATCH
    # --------------------------------------------------------

    print("\nA. LATEST BATCH EXECUTION STATUS")

    batch_logs = hook.get_records(
        """
        SELECT DISTINCT ON (batch_name)
            run_id,
            pipeline_step,
            batch_name,
            rows_processed,
            rows_inserted,
            rows_updated,
            rows_rejected,
            status,
            executed_at
        FROM governance.pipeline_execution_logs
        WHERE batch_name IN (
            'batch_1_initial',
            'batch_2_week53',
            'batch_3_week54'
        )
        ORDER BY batch_name, run_id DESC;
        """
    )

    latest_batches = {
        row[2]: row for row in batch_logs
    }

    for batch_name in expected_batches:

        if batch_name not in latest_batches:
            raise Exception(
                f"Governance audit failed: "
                f"No execution log found for {batch_name}."
            )

        row = latest_batches[batch_name]

        (
            run_id,
            pipeline_step,
            batch_name,
            rows_processed,
            rows_inserted,
            rows_updated,
            rows_rejected,
            status,
            executed_at,
        ) = row

        print(f"\nBatch: {batch_name}")
        print(f"Run ID: {run_id}")
        print(f"Pipeline step: {pipeline_step}")
        print(f"Status: {status}")
        print(f"Rows processed: {rows_processed}")
        print(f"Rows inserted: {rows_inserted}")
        print(f"Rows updated: {rows_updated}")
        print(f"Rows rejected: {rows_rejected}")
        print(f"Executed at: {executed_at}")

        if status != "SUCCESS":
            raise Exception(
                f"Governance audit detected a failed batch: "
                f"{batch_name}, status={status}"
            )

    print("\n[OK] All three batches have SUCCESS status.")

    # --------------------------------------------------------
    # B. TOTAL QUARANTINE COUNT
    # --------------------------------------------------------

    print("\nB. DATA QUALITY QUARANTINE SUMMARY")

    quarantine_total = hook.get_first(
        """
        SELECT COUNT(*)
        FROM governance.data_quality_quarantine;
        """
    )[0]

    print(
        f"Total quarantined records: {quarantine_total}"
    )

    # --------------------------------------------------------
    # C. QUARANTINE DETAILS BY BATCH, TABLE AND RULE
    # --------------------------------------------------------

    print("\nC. QUARANTINE DETAILS")

    quarantine_details = hook.get_records(
        """
        SELECT
            batch_id,
            source_table,
            error_rule_code,
            COUNT(*) AS rejected_rows
        FROM governance.data_quality_quarantine
        GROUP BY
            batch_id,
            source_table,
            error_rule_code
        ORDER BY
            batch_id,
            source_table,
            error_rule_code;
        """
    )

    if not quarantine_details:
        print("No quarantined records found.")

    else:
        for row in quarantine_details:

            batch_id, source_table, rule_code, rejected_rows = row

            print(
                f"Batch: {batch_id} | "
                f"Source: {source_table} | "
                f"Rule: {rule_code} | "
                f"Rejected: {rejected_rows}"
            )

    # --------------------------------------------------------
    # D. FINAL AUDIT SUMMARY
    # --------------------------------------------------------

    print("\nD. FINAL GOVERNANCE SUMMARY")

    print(f"Validated batches: {len(expected_batches)}/3")
    print(f"Total quarantined records: {quarantine_total}")

    print(
        "Quarantine records are reported for monitoring. "
        "Their presence does not automatically fail the pipeline."
    )

    print("\n[OK] GOVERNANCE AUDIT COMPLETED SUCCESSFULLY")

    print("=" * 60)


# ============================================================
# 5. DAG DEFINITION
# ============================================================

with DAG(
    dag_id="hr_absenteeism_pipeline",

    default_args=default_args,

    description=(
        "HR ELT Pipeline: "
        "PostgreSQL Staging -> Core -> Analytics -> Governance"
    ),

    start_date=datetime(2025, 1, 1),

    schedule="@weekly",

    catchup=False,

    max_active_runs=1,

    tags=[
        "hr",
        "elt",
        "workshop2",
        "postgresql"
    ],

) as dag:

    # ========================================================
    # TASK 1: VERIFY STAGING
    # ========================================================

    verify_staging = SQLExecuteQueryOperator(
        task_id="verify_staging_ready",

        conn_id="workshop2_DB_conn",

        sql="""
            DO $$
            BEGIN

                IF (
                    SELECT COUNT(*)
                    FROM staging.stg_employees
                ) = 0 THEN
                    RAISE EXCEPTION
                    'staging.stg_employees is empty!';
                END IF;

                IF (
                    SELECT COUNT(*)
                    FROM staging.stg_weekly_workload
                ) = 0 THEN
                    RAISE EXCEPTION
                    'staging.stg_weekly_workload is empty!';
                END IF;

                IF (
                    SELECT COUNT(*)
                    FROM staging.stg_absences
                ) = 0 THEN
                    RAISE EXCEPTION
                    'staging.stg_absences is empty!';
                END IF;

                IF (
                    SELECT COUNT(*)
                    FROM staging.stg_employee_surveys
                ) = 0 THEN
                    RAISE EXCEPTION
                    'staging.stg_employee_surveys is empty!';
                END IF;

            END $$;
        """,

        execution_timeout=timedelta(minutes=5),
    )


    # ========================================================
    # TASK 2: BATCH 1 - INITIAL LOAD
    # ========================================================

    process_batch1 = PythonOperator(
        task_id="execute_and_validate_batch1",

        python_callable=execute_and_validate_batch,

        op_kwargs={
            "procedure_name": "sp_load_batch1_initial",
            "batch_name": "batch_1_initial",
        },

        retries=0,

        execution_timeout=timedelta(minutes=10),
    )


    # ========================================================
    # TASK 3: BATCH 2 - WEEK 53
    # ========================================================

    process_batch2 = PythonOperator(
        task_id="execute_and_validate_batch2",

        python_callable=execute_and_validate_batch,

        op_kwargs={
            "procedure_name": "sp_load_batch2_week53",
            "batch_name": "batch_2_week53",
        },

        retries=0,

        execution_timeout=timedelta(minutes=10),
    )


    # ========================================================
    # TASK 4: BATCH 3 - WEEK 54
    # ========================================================

    process_batch3 = PythonOperator(
        task_id="execute_and_validate_batch3",

        python_callable=execute_and_validate_batch,

        op_kwargs={
            "procedure_name": "sp_load_batch3_week54",
            "batch_name": "batch_3_week54",
        },

        retries=0,

        execution_timeout=timedelta(minutes=10),
    )


    # ========================================================
    # TASK 5: VALIDATE ANALYTICS VIEWS
    # ========================================================

    validate_analytics = PythonOperator(
        task_id="validate_analytics_views",

        python_callable=validate_analytics_views,

        retries=0,

        execution_timeout=timedelta(minutes=10),
    )


    # ========================================================
    # TASK 6: GOVERNANCE AUDIT
    # ========================================================

    audit_governance = PythonOperator(
        task_id="audit_pipeline_logs_and_quarantine",

        python_callable=audit_pipeline_logs_and_quarantine,

        retries=0,

        execution_timeout=timedelta(minutes=5),
    )


    # ========================================================
    # 7. TASK DEPENDENCIES
    # ========================================================

    (
        verify_staging
        >> process_batch1
        >> process_batch2
        >> process_batch3
        >> validate_analytics
        >> audit_governance
    )
