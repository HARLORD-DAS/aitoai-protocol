-- AIPG (AI-to-AI Protocol Generator) Supabase PostgreSQL Schema
-- Apply in the Supabase SQL Editor or via Supabase CLI migrations.

create extension if not exists pgcrypto;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
security invoker
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table if not exists public.agents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  name text not null,
  language text not null,
  framework text default 'Custom',
  role text default 'general',
  capabilities jsonb not null default '[]'::jsonb,
  supported_formats jsonb not null default '["application/json"]'::jsonb,
  auth_scheme text not null default 'none',
  input_schema jsonb not null default '{}'::jsonb,
  output_schema jsonb not null default '{}'::jsonb,
  endpoint_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.protocols (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  protocol_id text not null,
  name text not null,
  sender_agent_id uuid references public.agents(id) on delete set null,
  receiver_agent_id uuid references public.agents(id) on delete set null,
  version text not null,
  communication_method text not null default 'http_json',
  generation_mode text not null default 'rule_based',
  explanation text,
  missing_information jsonb not null default '[]'::jsonb,
  definition jsonb not null,
  validation_status text not null default 'not_validated',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.validation_results (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  protocol_id uuid references public.protocols(id) on delete cascade,
  valid boolean not null,
  result jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.compatibility_predictions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  sender_agent_id uuid references public.agents(id) on delete set null,
  receiver_agent_id uuid references public.agents(id) on delete set null,
  deterministic_compatible boolean not null,
  ml_model_trained boolean not null default false,
  predicted_category text,
  compatibility_probability double precision,
  risk_classification text not null,
  prediction_source text not null,
  feature_summary jsonb not null default '{}'::jsonb,
  result jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.simulation_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  protocol_id uuid references public.protocols(id) on delete set null,
  sender_agent_id uuid references public.agents(id) on delete set null,
  receiver_agent_id uuid references public.agents(id) on delete set null,
  status text not null,
  request_payload jsonb,
  response_payload jsonb,
  steps jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.ml_training_metadata (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  model_version text not null,
  dataset_source text not null,
  is_synthetic boolean not null default true,
  sample_count integer not null,
  train_count integer not null,
  test_count integer not null,
  accuracy double precision not null,
  precision_score double precision not null,
  recall_score double precision not null,
  f1_score double precision not null,
  confusion_matrix jsonb not null,
  feature_names jsonb not null,
  training_config jsonb not null default '{}'::jsonb,
  status text not null default 'trained',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Indexes for foreign keys and common queries
create index if not exists idx_agents_user_id on public.agents(user_id);
create index if not exists idx_protocols_user_id on public.protocols(user_id);
create index if not exists idx_protocols_sender_id on public.protocols(sender_agent_id);
create index if not exists idx_protocols_receiver_id on public.protocols(receiver_agent_id);
create index if not exists idx_validation_results_protocol_id on public.validation_results(protocol_id);
create index if not exists idx_compat_predictions_sender_id on public.compatibility_predictions(sender_agent_id);
create index if not exists idx_compat_predictions_receiver_id on public.compatibility_predictions(receiver_agent_id);
create index if not exists idx_simulation_logs_protocol_id on public.simulation_logs(protocol_id);
create index if not exists idx_ml_training_metadata_created_at on public.ml_training_metadata(created_at desc);

-- updated_at triggers
drop trigger if exists trg_agents_updated_at on public.agents;
create trigger trg_agents_updated_at before update on public.agents for each row execute function public.set_updated_at();

drop trigger if exists trg_protocols_updated_at on public.protocols;
create trigger trg_protocols_updated_at before update on public.protocols for each row execute function public.set_updated_at();

drop trigger if exists trg_validation_results_updated_at on public.validation_results;
create trigger trg_validation_results_updated_at before update on public.validation_results for each row execute function public.set_updated_at();

drop trigger if exists trg_compatibility_predictions_updated_at on public.compatibility_predictions;
create trigger trg_compatibility_predictions_updated_at before update on public.compatibility_predictions for each row execute function public.set_updated_at();

drop trigger if exists trg_simulation_logs_updated_at on public.simulation_logs;
create trigger trg_simulation_logs_updated_at before update on public.simulation_logs for each row execute function public.set_updated_at();

drop trigger if exists trg_ml_training_metadata_updated_at on public.ml_training_metadata;
create trigger trg_ml_training_metadata_updated_at before update on public.ml_training_metadata for each row execute function public.set_updated_at();

-- Row Level Security
alter table public.agents enable row level security;
alter table public.protocols enable row level security;
alter table public.validation_results enable row level security;
alter table public.compatibility_predictions enable row level security;
alter table public.simulation_logs enable row level security;
alter table public.ml_training_metadata enable row level security;

drop policy if exists "Users manage own agents" on public.agents;
create policy "Users manage own agents" on public.agents
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own protocols" on public.protocols;
create policy "Users manage own protocols" on public.protocols
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own validation results" on public.validation_results;
create policy "Users manage own validation results" on public.validation_results
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own compatibility predictions" on public.compatibility_predictions;
create policy "Users manage own compatibility predictions" on public.compatibility_predictions
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own simulation logs" on public.simulation_logs;
create policy "Users manage own simulation logs" on public.simulation_logs
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own ml training metadata" on public.ml_training_metadata;
create policy "Users manage own ml training metadata" on public.ml_training_metadata
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
