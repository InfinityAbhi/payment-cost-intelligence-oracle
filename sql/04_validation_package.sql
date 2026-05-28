WHENEVER SQLERROR EXIT SQL.SQLCODE
SET DEFINE OFF

CREATE OR REPLACE PACKAGE pkg_payment_reports AS
    PROCEDURE run_monthly_validation(
        p_report_month IN DATE,
        p_run_id OUT NUMBER
    );
END pkg_payment_reports;
/

CREATE OR REPLACE PACKAGE BODY pkg_payment_reports AS
    PROCEDURE run_monthly_validation(
        p_report_month IN DATE,
        p_run_id OUT NUMBER
    ) IS
        v_report_month DATE := TRUNC(p_report_month, 'MM');
        v_total NUMBER;
        v_high NUMBER;
        v_medium NUMBER;
        v_low NUMBER;
    BEGIN
        INSERT INTO report_runs (
            report_run_id,
            report_month,
            cadence,
            status,
            run_notes
        )
        VALUES (
            report_run_seq.NEXTVAL,
            v_report_month,
            'MONTHLY',
            'RUNNING',
            'Automated monthly validation run from pkg_payment_reports.'
        )
        RETURNING report_run_id INTO p_run_id;

        INSERT INTO validation_results (
            validation_result_id,
            report_run_id,
            settlement_month,
            exception_type,
            severity,
            entity_type,
            entity_id,
            client_id,
            location_id,
            exception_key,
            exception_message,
            detected_ts
        )
        SELECT
            validation_result_seq.NEXTVAL,
            p_run_id,
            settlement_month,
            exception_type,
            severity,
            entity_type,
            entity_id,
            client_id,
            location_id,
            exception_key,
            exception_message,
            detected_ts
        FROM v_validation_exception_live
        WHERE settlement_month = v_report_month;

        SELECT
            COUNT(*),
            SUM(CASE WHEN severity = 'HIGH' THEN 1 ELSE 0 END),
            SUM(CASE WHEN severity = 'MEDIUM' THEN 1 ELSE 0 END),
            SUM(CASE WHEN severity = 'LOW' THEN 1 ELSE 0 END)
        INTO v_total, v_high, v_medium, v_low
        FROM validation_results
        WHERE report_run_id = p_run_id;

        UPDATE report_runs
        SET
            total_exceptions = NVL(v_total, 0),
            high_exceptions = NVL(v_high, 0),
            medium_exceptions = NVL(v_medium, 0),
            low_exceptions = NVL(v_low, 0),
            status = CASE WHEN NVL(v_high, 0) > 0 THEN 'FAILED_VALIDATION' ELSE 'PASSED_VALIDATION' END,
            completed_ts = SYSTIMESTAMP
        WHERE report_run_id = p_run_id;

        COMMIT;
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK;
            RAISE;
    END run_monthly_validation;
END pkg_payment_reports;
/

