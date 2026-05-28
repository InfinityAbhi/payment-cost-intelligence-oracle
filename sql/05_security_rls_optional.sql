WHENEVER SQLERROR EXIT SQL.SQLCODE
SET DEFINE OFF

CREATE TABLE client_user_access (
    username VARCHAR2(128) NOT NULL,
    client_id NUMBER(10) NOT NULL,
    access_role VARCHAR2(40) DEFAULT 'CLIENT_VIEWER' NOT NULL,
    granted_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_client_user_access PRIMARY KEY (username, client_id),
    CONSTRAINT fk_cua_client FOREIGN KEY (client_id) REFERENCES clients(client_id)
);

CREATE OR REPLACE PACKAGE pkg_pci_security AS
    PROCEDURE set_client(p_client_id IN NUMBER);
    PROCEDURE clear_client;
    FUNCTION client_predicate(
        p_schema_name IN VARCHAR2,
        p_object_name IN VARCHAR2
    ) RETURN VARCHAR2;
END pkg_pci_security;
/

CREATE OR REPLACE PACKAGE BODY pkg_pci_security AS
    PROCEDURE set_client(p_client_id IN NUMBER) IS
    BEGIN
        DBMS_SESSION.SET_CONTEXT('PCI_CLIENT_CTX', 'CLIENT_ID', TO_CHAR(p_client_id));
    END set_client;

    PROCEDURE clear_client IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('PCI_CLIENT_CTX', NULL, 'CLIENT_ID');
    END clear_client;

    FUNCTION client_predicate(
        p_schema_name IN VARCHAR2,
        p_object_name IN VARCHAR2
    ) RETURN VARCHAR2 IS
        v_client_id VARCHAR2(40);
    BEGIN
        v_client_id := SYS_CONTEXT('PCI_CLIENT_CTX', 'CLIENT_ID');

        IF SYS_CONTEXT('USERENV', 'SESSION_USER') IN ('PCI', 'PCI_ADMIN') THEN
            RETURN '1=1';
        END IF;

        IF v_client_id IS NOT NULL THEN
            RETURN 'client_id = ' || v_client_id;
        END IF;

        RETURN 'client_id IN (
            SELECT client_id
            FROM client_user_access
            WHERE UPPER(username) = SYS_CONTEXT(''USERENV'', ''SESSION_USER'')
        )';
    END client_predicate;
END pkg_pci_security;
/

CREATE OR REPLACE CONTEXT pci_client_ctx USING pkg_pci_security;

BEGIN
    DBMS_RLS.ADD_POLICY(
        object_schema => USER,
        object_name => 'CLIENTS',
        policy_name => 'CLIENTS_RLS_POLICY',
        function_schema => USER,
        policy_function => 'PKG_PCI_SECURITY.CLIENT_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema => USER,
        object_name => 'MERCHANT_LOCATIONS',
        policy_name => 'LOCATIONS_RLS_POLICY',
        function_schema => USER,
        policy_function => 'PKG_PCI_SECURITY.CLIENT_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema => USER,
        object_name => 'PAYMENT_TRANSACTIONS',
        policy_name => 'TRANSACTIONS_RLS_POLICY',
        function_schema => USER,
        policy_function => 'PKG_PCI_SECURITY.CLIENT_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema => USER,
        object_name => 'CHARGEBACKS',
        policy_name => 'CHARGEBACKS_RLS_POLICY',
        function_schema => USER,
        policy_function => 'PKG_PCI_SECURITY.CLIENT_PREDICATE',
        statement_types => 'SELECT'
    );
END;
/
