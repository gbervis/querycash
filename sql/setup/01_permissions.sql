-- ============================================================
-- Administrative permissions
-- ============================================================

GRANT ALL PRIVILEGES
ON ALL TABLES IN SCHEMA public
TO synthetic_admin;

GRANT ALL PRIVILEGES
ON ALL SEQUENCES IN SCHEMA public
TO synthetic_admin;


-- Apply the same permissions to future objects created
-- by synthetic_owner.

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT ALL PRIVILEGES ON TABLES
TO synthetic_admin;

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT ALL PRIVILEGES ON SEQUENCES
TO synthetic_admin;

-- ============================================================
-- Testing permissions
-- ============================================================

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA public
TO synthetic_test;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO synthetic_test;

GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA public
TO synthetic_test;


-- Apply the same permissions to future objects created
-- by synthetic_owner.

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO synthetic_test;

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT USAGE, SELECT ON SEQUENCES
TO synthetic_test;

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT EXECUTE ON FUNCTIONS
TO synthetic_test;

-- ============================================================
--  Business application permissions
-- ============================================================
GRANT SELECT
ON ALL TABLES IN SCHEMA public
TO synthetic_business;

GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA public
TO synthetic_business;

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT EXECUTE ON FUNCTIONS
TO synthetic_business;

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT SELECT ON TABLES
TO synthetic_business;

-- ============================================================
-- Auditor permissions
-- ============================================================

GRANT SELECT
ON ALL TABLES IN SCHEMA public
TO auditor;


-- Apply the same permissions to future objects created
-- by synthetic_owner.

ALTER DEFAULT PRIVILEGES FOR ROLE synthetic_owner
IN SCHEMA public
GRANT SELECT ON TABLES
TO auditor;