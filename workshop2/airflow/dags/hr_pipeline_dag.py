from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator

default_args = {
    "owner": "hr_data_engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "email_on_failure": False,
}

with DAG(
    dag_id="hr_absenteeism_pipeline",
    default_args=default_args,
    description="Pipeline ELT HR Absenteeism : Staging (KNIME) -> Core (Batches 1, 2, 3) -> Audit",
    start_date=datetime(2025, 1, 1),
    schedule="@weekly",
    catchup=False,
    tags=["hr", "elt", "workshop2", "postgresql"],
) as dag:

    # Les procédures capturent leurs erreurs : on lit le dernier statut du log
    # et on fait échouer la tâche s'il n'est pas SUCCESS.
    def check_load(task_id, batch_name):
        return SQLExecuteQueryOperator(
            task_id=task_id,
            conn_id="hr_pipeline_db_conn",
            sql=f"""
                DO $$
                BEGIN
                    IF (SELECT status FROM governance.pipeline_execution_logs
                        WHERE batch_name = '{batch_name}'
                        ORDER BY run_id DESC LIMIT 1) IS DISTINCT FROM 'SUCCESS' THEN
                        RAISE EXCEPTION 'Load failed for {batch_name}';
                    END IF;
                END $$;
            """,
            retries=0,  # relancer la vérification seule ne changerait rien
            execution_timeout=timedelta(minutes=5),
        )

    # 1. Vérification que KNIME a bien alimenté les tables principales de staging
    verify_staging = SQLExecuteQueryOperator(
        task_id="verify_staging_ready",
        conn_id="hr_pipeline_db_conn",
        sql="""
            DO $$
            BEGIN
                IF (SELECT COUNT(*) FROM staging.stg_employees) = 0 THEN
                    RAISE EXCEPTION 'staging.stg_employees est vide ! Exécutez KNIME d''abord.';
                END IF;
                IF (SELECT COUNT(*) FROM staging.stg_weekly_workload) = 0 THEN
                    RAISE EXCEPTION 'staging.stg_weekly_workload est vide ! Exécutez KNIME d''abord.';
                END IF;
                IF (SELECT COUNT(*) FROM staging.stg_absences) = 0 THEN
                    RAISE EXCEPTION 'staging.stg_absences est vide ! Exécutez KNIME d''abord.';
                END IF;
                IF (SELECT COUNT(*) FROM staging.stg_employee_surveys) = 0 THEN
                    RAISE EXCEPTION 'staging.stg_employee_surveys est vide ! Exécutez KNIME d''abord.';
                END IF;
            END $$;
        """,
        execution_timeout=timedelta(minutes=5),
    )

    # 2. Batch 1 : Chargement initial dédupliqué (Full Load)
    load_batch1 = SQLExecuteQueryOperator(
        task_id="call_sp_load_batch1_initial",
        conn_id="hr_pipeline_db_conn",
        sql="CALL core.sp_load_batch1_initial();",
        execution_timeout=timedelta(minutes=10),
    )
    check_batch1 = check_load("check_batch1", "batch_1_initial")

    # 3. Batch 2 : Chargement incrémental Semaine 53 (UPSERT)
    load_batch2 = SQLExecuteQueryOperator(
        task_id="call_sp_load_batch2_week53",
        conn_id="hr_pipeline_db_conn",
        sql="CALL core.sp_load_batch2_week53();",
        execution_timeout=timedelta(minutes=10),
    )
    check_batch2 = check_load("check_batch2", "batch_2_week53")

    # 4. Batch 3 : Corrections Semaine 54 (UPSERT)
    load_batch3 = SQLExecuteQueryOperator(
        task_id="call_sp_load_batch3_week54",
        conn_id="hr_pipeline_db_conn",
        sql="CALL core.sp_load_batch3_week54();",
        execution_timeout=timedelta(minutes=10),
    )
    check_batch3 = check_load("check_batch3", "batch_3_week54")

    # 5. Audit automatique post-exécution (governance)
    audit_governance = SQLExecuteQueryOperator(
        task_id="audit_pipeline_logs_and_quarantine",
        conn_id="hr_pipeline_db_conn",
        sql="""
            SELECT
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
            ORDER BY executed_at DESC
            LIMIT 10;
        """,
        execution_timeout=timedelta(minutes=5),
    )

    # Ordre strict d'exécution
    (
        verify_staging
        >> load_batch1 >> check_batch1
        >> load_batch2 >> check_batch2
        >> load_batch3 >> check_batch3
        >> audit_governance
    )