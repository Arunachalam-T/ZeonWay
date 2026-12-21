-- Run in the existing Supabase project as its database administrator.
-- Set a strong password and LOGIN for zeonway_runtime separately after applying this migration.
begin;

do $$ begin
    if not exists (select 1 from pg_roles where rolname = 'zeonway_runtime') then
        create role zeonway_runtime nologin noinherit nosuperuser nocreatedb nocreaterole;
    end if;
end $$;

create schema if not exists zeon_private;
revoke all on schema zeon_private from public;
grant usage on schema zeon_private to zeonway_runtime;

create table if not exists zeon_private.sessions (
    sid text primary key,
    user_id uuid not null references auth.users(id) on delete cascade,
    email text not null,
    token text not null,
    name text not null,
    expires_at timestamptz not null
);
create index if not exists zeon_session_user on zeon_private.sessions(user_id);
create index if not exists zeon_session_expiry on zeon_private.sessions(expires_at);

create table if not exists zeon_private.rate_limits (
    bucket text primary key,
    count integer not null check (count > 0),
    expires_at timestamptz not null
);
create index if not exists zeon_rate_expiry on zeon_private.rate_limits(expires_at);

revoke all on all tables in schema zeon_private from public;
grant select, insert, update, delete on zeon_private.sessions, zeon_private.rate_limits to zeonway_runtime;
commit;
