-- National Indian Bank — Spreadsheet Analytics Schema, Storage Bucket & RLS
-- Independent module tables strictly isolated per authenticated user via RLS.

create table if not exists public.spreadsheet_datasets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  file_name text not null,
  file_format text not null check (file_format in ('xlsx', 'xls', 'csv')),
  file_size_bytes bigint not null check (file_size_bytes > 0),
  storage_path text,
  corrected_storage_path text,
  sheet_names jsonb not null default '[]'::jsonb,
  total_rows integer not null default 0,
  total_columns integer not null default 0,
  preview_data jsonb not null default '{}'::jsonb,
  workbook_data jsonb not null default '{}'::jsonb,
  analysis_status text not null default 'uploaded' check (analysis_status in ('uploaded', 'analyzing', 'completed', 'failed')),
  uploaded_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.spreadsheet_analysis_reports (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid not null references public.spreadsheet_datasets(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  file_name text not null,
  engine_mode text not null check (engine_mode in ('gemini', 'deterministic_fallback', 'mixed')),
  quality_assessment text not null,
  dataset_overview jsonb not null,
  summary_counts jsonb not null,
  issues jsonb not null default '[]'::jsonb,
  agent_findings jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.spreadsheet_correction_history (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references public.spreadsheet_analysis_reports(id) on delete cascade,
  dataset_id uuid not null references public.spreadsheet_datasets(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  approved_count integer not null default 0,
  rejected_count integer not null default 0,
  manual_count integer not null default 0,
  corrections_snapshot jsonb not null default '[]'::jsonb,
  applied_at timestamptz not null default now()
);

create index if not exists idx_spreadsheet_datasets_user_id on public.spreadsheet_datasets(user_id, uploaded_at desc);
create index if not exists idx_spreadsheet_reports_dataset_id on public.spreadsheet_analysis_reports(dataset_id, created_at desc);
create index if not exists idx_spreadsheet_reports_user_id on public.spreadsheet_analysis_reports(user_id, created_at desc);
create index if not exists idx_spreadsheet_corrections_report_id on public.spreadsheet_correction_history(report_id, applied_at desc);
create index if not exists idx_spreadsheet_corrections_user_id on public.spreadsheet_correction_history(user_id);

drop trigger if exists trg_spreadsheet_datasets_updated_at on public.spreadsheet_datasets;
create trigger trg_spreadsheet_datasets_updated_at
  before update on public.spreadsheet_datasets
  for each row execute function public.aipg_tx_set_updated_at();

drop trigger if exists trg_spreadsheet_reports_updated_at on public.spreadsheet_analysis_reports;
create trigger trg_spreadsheet_reports_updated_at
  before update on public.spreadsheet_analysis_reports
  for each row execute function public.aipg_tx_set_updated_at();

grant select, insert, update, delete on public.spreadsheet_datasets, public.spreadsheet_analysis_reports to authenticated;
grant select, insert, delete on public.spreadsheet_correction_history to authenticated;

alter table public.spreadsheet_datasets enable row level security;
alter table public.spreadsheet_analysis_reports enable row level security;
alter table public.spreadsheet_correction_history enable row level security;

drop policy if exists "Users manage own spreadsheet datasets" on public.spreadsheet_datasets;
create policy "Users manage own spreadsheet datasets" on public.spreadsheet_datasets
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own spreadsheet reports" on public.spreadsheet_analysis_reports;
create policy "Users manage own spreadsheet reports" on public.spreadsheet_analysis_reports
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users manage own spreadsheet corrections" on public.spreadsheet_correction_history;
create policy "Users manage own spreadsheet corrections" on public.spreadsheet_correction_history
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Private storage bucket for user spreadsheet uploads
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'spreadsheet-uploads',
  'spreadsheet-uploads',
  false,
  15728640,
  array[
    'text/csv',
    'application/csv',
    'application/vnd.ms-excel',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/octet-stream'
  ]
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "Users read own spreadsheet storage objects" on storage.objects;
create policy "Users read own spreadsheet storage objects" on storage.objects
  for select to authenticated
  using (bucket_id = 'spreadsheet-uploads' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists "Users upload own spreadsheet storage objects" on storage.objects;
create policy "Users upload own spreadsheet storage objects" on storage.objects
  for insert to authenticated
  with check (bucket_id = 'spreadsheet-uploads' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists "Users update own spreadsheet storage objects" on storage.objects;
create policy "Users update own spreadsheet storage objects" on storage.objects
  for update to authenticated
  using (bucket_id = 'spreadsheet-uploads' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'spreadsheet-uploads' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists "Users delete own spreadsheet storage objects" on storage.objects;
create policy "Users delete own spreadsheet storage objects" on storage.objects
  for delete to authenticated
  using (bucket_id = 'spreadsheet-uploads' and (storage.foldername(name))[1] = (select auth.uid())::text);
