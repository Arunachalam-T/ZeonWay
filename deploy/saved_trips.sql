-- Apply once in the linked Supabase project. No existing trip tables are modified.
begin;
create table public.zeon_saved_routes (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null default auth.uid() references auth.users(id) on delete cascade,
  slot smallint not null check (slot between 1 and 100),
  payload jsonb not null check (jsonb_typeof(payload) = 'object' and octet_length(payload::text) <= 8192),
  created timestamptz not null default now(),
  unique(owner, slot)
);
alter table public.zeon_saved_routes enable row level security;
revoke all on public.zeon_saved_routes from public, anon, authenticated;
grant select, delete on public.zeon_saved_routes to authenticated;
grant insert(slot,payload) on public.zeon_saved_routes to authenticated;
create policy zeon_read on public.zeon_saved_routes for select to authenticated
  using (owner = (select auth.uid()));
create policy zeon_save on public.zeon_saved_routes for insert to authenticated
  with check (owner = (select auth.uid()));
create policy zeon_delete on public.zeon_saved_routes for delete to authenticated
  using (owner = (select auth.uid()));
commit;
