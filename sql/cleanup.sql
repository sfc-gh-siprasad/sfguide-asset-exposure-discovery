-- Asset Exposure Discovery: cleanup. Removes everything sql/setup.sql created. Safe to re-run.
-- Runs as ACCOUNTADMIN, which inherits EXPOSURE_ROLE through SYSADMIN (see setup.sql), so it can drop the
-- database even after a partial run, or after the role is already gone.
USE ROLE ACCOUNTADMIN;   -- the role used in Part A of setup.sql; change both if you used another
DROP DATABASE IF EXISTS EXPOSURE_DISCOVERY;   -- tables, dynamic table, function, suggestions, decisions
DROP WAREHOUSE IF EXISTS EXPOSURE_WH;
DROP ROLE IF EXISTS EXPOSURE_ROLE;
