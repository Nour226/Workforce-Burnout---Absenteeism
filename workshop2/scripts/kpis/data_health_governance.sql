CREATE OR REPLACE VIEW analytics.vw_data_health_quarantine AS
SELECT
    source_table,
    error_rule_code,
    batch_id,
    COUNT(*) AS rejected_rows
FROM governance.data_quality_quarantine
GROUP BY source_table, error_rule_code, batch_id;

CREATE OR REPLACE VIEW analytics.vw_data_health_pipeline_status AS
SELECT
    status,
    COUNT(*) AS execution_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_runs
FROM governance.pipeline_execution_logs
GROUP BY status;