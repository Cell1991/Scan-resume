-- Initial schema for Scan-Resume (PostgreSQL + pgvector)
create extension if not exists vector;

create table if not exists public.resumes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  title text not null default 'Untitled Resume',
  raw_text text not null,
  file_path text,
  is_ats_friendly boolean not null default true,
  embedding vector(1536),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.job_descriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  company text,
  role_title text not null,
  source_url text,
  raw_text text not null,
  embedding vector(1536),
  created_at timestamptz not null default now()
);

create table if not exists public.scans (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  resume_id uuid references public.resumes(id) on delete cascade,
  jd_id uuid references public.job_descriptions(id) on delete cascade,
  match_score numeric(5,2) not null,
  grade text not null,
  ats_passed boolean not null,
  missing_hard_skills jsonb not null default '[]'::jsonb,
  missing_soft_skills jsonb not null default '[]'::jsonb,
  critique jsonb,
  created_at timestamptz not null default now()
);
