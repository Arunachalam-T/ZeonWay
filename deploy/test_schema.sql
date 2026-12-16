-- CI only, on a disposable empty PostgreSQL database.
create role anon;
create role authenticated;
create schema auth;
create table auth.users (id uuid primary key);
insert into auth.users values ('00000000-0000-0000-0000-000000000001'), ('00000000-0000-0000-0000-000000000002');
create function auth.uid() returns uuid language sql stable as
  $$ select current_setting('request.jwt.claim.sub',true)::uuid $$;
grant usage on schema auth to authenticated;
