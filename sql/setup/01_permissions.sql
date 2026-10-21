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