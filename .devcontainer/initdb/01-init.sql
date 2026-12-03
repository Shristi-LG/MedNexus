-- Runs once, when the Postgres volume is first created.
CREATE ROLE mednexus LOGIN PASSWORD 'mednexus';
CREATE DATABASE mednexus OWNER mednexus;
CREATE DATABASE mednexus_test OWNER mednexus;

-- Extensions need superuser rights, so they are created here rather than in migrations.
\connect mednexus
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;

\connect mednexus_test
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;
