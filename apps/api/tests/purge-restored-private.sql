-- Run against an isolated restored database before it can accept traffic.
\set ON_ERROR_STOP on
BEGIN;
DELETE FROM credevia.plan_shares;
DELETE FROM credevia.demo_sessions;
COMMIT;
