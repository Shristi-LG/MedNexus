-- Runs once, when the database volume is first created (as the postgres superuser).
-- The app connects as "mednexus", a non-superuser that owns its database, so the
-- append-only grants on audit_logs (Milestone 2) actually bind.
CREATE ROLE mednexus LOGIN PASSWORD 'mednexus';
CREATE DATABASE mednexus OWNER mednexus;
