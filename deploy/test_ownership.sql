-- CI only, never run on Supabase.
do $$ begin
  if has_table_privilege('anon','public.zeon_saved_routes','SELECT')
    or has_column_privilege('authenticated','public.zeon_saved_routes','owner','INSERT') then
    raise exception 'Excessive grants';
  end if;
end $$;
set role authenticated;
set request.jwt.claim.sub = '00000000-0000-0000-0000-000000000001';
insert into public.zeon_saved_routes (slot,payload) values (1,'{}') returning id;
set request.jwt.claim.sub = '00000000-0000-0000-0000-000000000002';
do $$ begin
  if exists(select 1 from public.zeon_saved_routes) then raise exception 'Cross-account read'; end if;
  delete from public.zeon_saved_routes;
  if found then raise exception 'Cross-account delete'; end if;
end $$;
insert into public.zeon_saved_routes (slot,payload) values (1,'{}');
set request.jwt.claim.sub = '00000000-0000-0000-0000-000000000001';
do $$ begin
  if (select count(*) from public.zeon_saved_routes)<>1 then raise exception 'Ownership mismatch'; end if;
  delete from public.zeon_saved_routes;
  if not found then raise exception 'Owner deletion failed'; end if;
end $$;
reset role;
