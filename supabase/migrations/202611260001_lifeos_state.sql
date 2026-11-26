create schema if not exists lifeos_private;

revoke all on schema lifeos_private from public, anon, authenticated;

create table if not exists lifeos_private.sqlite_snapshots (
    owner_id uuid primary key,
    database_bytes bytea not null check (octet_length(database_bytes) between 1 and 67108864)
);

revoke all on table lifeos_private.sqlite_snapshots from public, anon, authenticated;
