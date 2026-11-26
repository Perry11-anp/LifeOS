create table if not exists lifeos_private.transfer_parts (
    owner_id uuid not null,
    transfer_id uuid not null,
    direction text not null check (direction in ('upload', 'download')),
    part_index smallint not null check (part_index between 0 and 32),
    payload bytea not null check (
        octet_length(payload) between 1 and least(2097152, 68157440 - part_index * 2097152)
    ),
    expires_at timestamptz not null default (current_timestamp + interval '1 hour'),
    primary key (owner_id, transfer_id, direction, part_index)
);

create index if not exists transfer_parts_expires_at_index on lifeos_private.transfer_parts (expires_at);

revoke all on table lifeos_private.transfer_parts from public, anon, authenticated;
