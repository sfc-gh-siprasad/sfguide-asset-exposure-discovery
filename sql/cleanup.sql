-- Asset Exposure Discovery: cleanup. Removes everything sql/setup.sql created.
-- EXPOSURE_ROLE owns the database (see setup.sql), so it drops the database first.
USE ROLE EXPOSURE_ROLE;
DROP DATABASE IF EXISTS EXPOSURE_DISCOVERY;   -- tables, dynamic table, function, suggestions, decisions
USE ROLE ACCOUNTADMIN;   -- the role used in Part A of setup.sql; change both if you used another
DROP WAREHOUSE IF EXISTS EXPOSURE_WH;
DROP ROLE IF EXISTS EXPOSURE_ROLE;
