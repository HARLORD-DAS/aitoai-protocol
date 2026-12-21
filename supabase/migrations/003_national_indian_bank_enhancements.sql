-- National Indian Bank — Banking Rule Versions & Profile Sync Enhancements
-- Safe additive migration with explicit RLS policies.

create table if not exists public.banking_rule_versions (
  version_code text primary key,
  title text not null,
  summary text not null,
  effective_from date not null,
  effective_to date,
  is_current boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

insert into public.banking_rule_versions (
  version_code, title, summary, effective_from, effective_to, is_current
) values (
  '2026.1',
  'National Indian Bank — RBI / NPCI & Demo Bank Ruleset v2026.1',
  'Baseline RBI/NPCI guidelines for UPI P2P/P2M, NEFT, IMPS, and RTGS alongside configurable illustrative bank-specific limits.',
  '2026-01-01',
  null,
  true
)
on conflict (version_code) do update set
  title = excluded.title,
  summary = excluded.summary,
  effective_from = excluded.effective_from,
  is_current = excluded.is_current;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'fk_banking_rule_configs_version'
  ) then
    alter table public.banking_rule_configs
      add constraint fk_banking_rule_configs_version
      foreign key (rule_version)
      references public.banking_rule_versions(version_code)
      on update cascade;
  end if;
end $$;

drop trigger if exists trg_banking_rule_versions_updated_at on public.banking_rule_versions;
create trigger trg_banking_rule_versions_updated_at
  before update on public.banking_rule_versions
  for each row execute function public.aipg_tx_set_updated_at();

grant select on public.banking_rule_versions to authenticated;

alter table public.banking_rule_versions enable row level security;

drop policy if exists "Authenticated users read banking rule versions" on public.banking_rule_versions;
create policy "Authenticated users read banking rule versions" on public.banking_rule_versions
  for select to authenticated
  using (true);
