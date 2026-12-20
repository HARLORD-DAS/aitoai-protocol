-- AIPG Banking Transaction Intelligence Platform Schema
-- Safe additive migration: creates dedicated banking intelligence tables with RLS.

create extension if not exists pgcrypto;

create or replace function public.aipg_tx_set_updated_at()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- 1. Customer records (demo records clearly separated via is_demo & record_scope)
create table if not exists public.tx_customers (
  id uuid primary key default gen_random_uuid(),
  customer_code text not null unique,
  full_name text not null,
  account_ref text not null,
  bank_name text,
  bank_code text,
  account_age_days integer not null default 365 check (account_age_days >= 0),
  kyc_status text not null default 'verified' check (kyc_status in ('verified', 'pending', 'incomplete')),
  typical_amount_inr numeric(14, 2) check (typical_amount_inr is null or typical_amount_inr > 0),
  avg_monthly_tx_count integer check (avg_monthly_tx_count is null or avg_monthly_tx_count >= 0),
  is_demo boolean not null default true,
  record_scope text not null default 'demo' check (record_scope in ('demo', 'production')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. Transaction records across all 19 amount ranges and payment modes
create table if not exists public.tx_records (
  id uuid primary key default gen_random_uuid(),
  transaction_code text not null unique,
  sender_customer_id uuid references public.tx_customers(id) on delete set null,
  sender_name text not null,
  receiver_name text not null,
  receiver_account_ref text,
  receiver_type text not null default 'individual' check (receiver_type in ('individual', 'merchant', 'corporate', 'unknown')),
  is_new_beneficiary boolean not null default false,
  amount numeric(14, 2) not null check (amount > 0),
  currency text not null default 'INR',
  payment_mode text not null check (payment_mode in ('UPI', 'NEFT', 'Net Banking', 'Account to Account', 'IMPS', 'RTGS')),
  underlying_rail text,
  transfer_type text not null default 'UNKNOWN' check (transfer_type in ('P2P', 'P2M', 'NEFT', 'IMPS', 'RTGS', 'INTERNAL', 'UNKNOWN')),
  merchant_category text,
  merchant_category_verified boolean not null default false,
  eligible_merchant_category boolean not null default false,
  bank_name text,
  bank_code text,
  bank_single_tx_limit numeric(14, 2),
  bank_daily_limit numeric(14, 2),
  daily_cumulative_amount numeric(14, 2),
  recent_24h_tx_count integer,
  recent_7d_tx_count integer,
  splitting_group_id text,
  purpose_description text,
  tx_timestamp timestamptz not null default now(),
  is_demo boolean not null default true,
  record_scope text not null default 'demo' check (record_scope in ('demo', 'production')),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 3. Configurable banking rule configurations (RBI/NPCI vs bank-specific)
create table if not exists public.banking_rule_configs (
  id uuid primary key default gen_random_uuid(),
  rule_code text not null unique,
  rule_version text not null default '2026.1',
  payment_mode text not null,
  underlying_rail text not null,
  transfer_type text not null default 'ANY',
  rule_scope text not null check (rule_scope in ('rbi_npci', 'bank_specific')),
  bank_code text,
  min_amount numeric(14, 2),
  max_amount numeric(14, 2),
  eligible_merchant_max_amount numeric(14, 2),
  daily_limit numeric(14, 2),
  rule_source text not null,
  effective_date date not null,
  description text not null,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 4. Agent validation reports (user-scoped via auth.users)
create table if not exists public.tx_validation_reports (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  transaction_record_id uuid references public.tx_records(id) on delete set null,
  transaction_code text not null,
  outcome text not null check (outcome in ('CLEAR', 'POTENTIALLY SUSPICIOUS', 'NEEDS REVIEW')),
  title text not null,
  engine_mode text not null check (engine_mode in ('gemini', 'deterministic_fallback', 'mixed')),
  rule_version text not null,
  transaction_snapshot jsonb not null,
  payment_limit_assessment jsonb not null,
  supporting_evidence jsonb not null default '[]'::jsonb,
  missing_information jsonb not null default '[]'::jsonb,
  disagreements jsonb not null default '[]'::jsonb,
  recommended_action text not null,
  disclaimer text not null,
  validated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

-- 5. Individual specialist agent findings (4 per validation report)
create table if not exists public.tx_agent_findings (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references public.tx_validation_reports(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  agent_order integer not null check (agent_order between 1 and 4),
  agent_key text not null check (agent_key in ('transaction_analysis', 'fraud_detection', 'banking_rules', 'independent_verification')),
  agent_name text not null,
  engine text not null check (engine in ('gemini', 'deterministic_fallback')),
  status text not null default 'completed',
  assessment text not null,
  summary text not null,
  findings jsonb not null default '[]'::jsonb,
  missing_information jsonb not null default '[]'::jsonb,
  challenged_claims jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

-- 6. Validation history log (user-scoped, fast listing)
create table if not exists public.tx_validation_history (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  report_id uuid not null references public.tx_validation_reports(id) on delete cascade,
  transaction_code text not null,
  sender_name text not null,
  receiver_name text not null,
  amount numeric(14, 2) not null,
  payment_mode text not null,
  outcome text not null check (outcome in ('CLEAR', 'POTENTIALLY SUSPICIOUS', 'NEEDS REVIEW')),
  rule_version text not null,
  engine_mode text not null,
  validated_at timestamptz not null default now()
);

-- Indexes
create index if not exists idx_tx_records_amount on public.tx_records(amount);
create index if not exists idx_tx_records_sender_customer_id on public.tx_records(sender_customer_id);
create index if not exists idx_tx_records_payment_mode on public.tx_records(payment_mode);
create index if not exists idx_tx_records_is_demo on public.tx_records(is_demo);
create index if not exists idx_banking_rule_configs_mode_rail on public.banking_rule_configs(payment_mode, underlying_rail, is_active);
create index if not exists idx_tx_validation_reports_user_id on public.tx_validation_reports(user_id, validated_at desc);
create index if not exists idx_tx_validation_reports_tx_code on public.tx_validation_reports(transaction_code);
create index if not exists idx_tx_agent_findings_report_id on public.tx_agent_findings(report_id, agent_order);
create index if not exists idx_tx_agent_findings_user_id on public.tx_agent_findings(user_id);
create index if not exists idx_tx_validation_history_user_id on public.tx_validation_history(user_id, validated_at desc);

-- Triggers
drop trigger if exists trg_tx_customers_updated_at on public.tx_customers;
create trigger trg_tx_customers_updated_at before update on public.tx_customers for each row execute function public.aipg_tx_set_updated_at();

drop trigger if exists trg_tx_records_updated_at on public.tx_records;
create trigger trg_tx_records_updated_at before update on public.tx_records for each row execute function public.aipg_tx_set_updated_at();

drop trigger if exists trg_banking_rule_configs_updated_at on public.banking_rule_configs;
create trigger trg_banking_rule_configs_updated_at before update on public.banking_rule_configs for each row execute function public.aipg_tx_set_updated_at();

-- Grants for Data API access (RLS enforces row-level access)
grant select on public.tx_customers, public.tx_records, public.banking_rule_configs to authenticated;
grant select, insert on public.tx_validation_reports, public.tx_agent_findings, public.tx_validation_history to authenticated;

-- Row Level Security
alter table public.tx_customers enable row level security;
alter table public.tx_records enable row level security;
alter table public.banking_rule_configs enable row level security;
alter table public.tx_validation_reports enable row level security;
alter table public.tx_agent_findings enable row level security;
alter table public.tx_validation_history enable row level security;

drop policy if exists "Authenticated users read demo customers" on public.tx_customers;
create policy "Authenticated users read demo customers" on public.tx_customers
  for select to authenticated
  using (is_demo = true);

drop policy if exists "Authenticated users read demo transactions" on public.tx_records;
create policy "Authenticated users read demo transactions" on public.tx_records
  for select to authenticated
  using (is_demo = true);

drop policy if exists "Authenticated users read active rule configs" on public.banking_rule_configs;
create policy "Authenticated users read active rule configs" on public.banking_rule_configs
  for select to authenticated
  using (is_active = true);

drop policy if exists "Users read own validation reports" on public.tx_validation_reports;
create policy "Users read own validation reports" on public.tx_validation_reports
  for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own validation reports" on public.tx_validation_reports;
create policy "Users insert own validation reports" on public.tx_validation_reports
  for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users read own agent findings" on public.tx_agent_findings;
create policy "Users read own agent findings" on public.tx_agent_findings
  for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own agent findings" on public.tx_agent_findings;
create policy "Users insert own agent findings" on public.tx_agent_findings
  for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users read own validation history" on public.tx_validation_history;
create policy "Users read own validation history" on public.tx_validation_history
  for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own validation history" on public.tx_validation_history;
create policy "Users insert own validation history" on public.tx_validation_history
  for insert to authenticated
  with check ((select auth.uid()) = user_id);
