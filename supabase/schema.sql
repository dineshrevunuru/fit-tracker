-- Fit Tracker — Supabase schema
-- Run this ONCE in your Supabase project: SQL Editor → New query → paste → Run.
-- Safe to re-run (idempotent).

-- ── Tables ──────────────────────────────────────────────────────────────────

-- One profile per user (their onboarding answers)
create table if not exists public.profiles (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  name       text,
  data       jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

-- One current AI-generated plan per user
create table if not exists public.plans (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  plan       jsonb not null,
  created_at timestamptz not null default now()
);

-- One row per user per day (meals logged, steps, workout done)
create table if not exists public.daily_logs (
  user_id      uuid not null references auth.users(id) on delete cascade,
  log_date     date not null,
  meals        jsonb not null default '[]'::jsonb,
  steps        integer not null default 0,
  workout_done boolean not null default false,
  updated_at   timestamptz not null default now(),
  primary key (user_id, log_date)
);

-- Weigh-ins
create table if not exists public.weights (
  user_id    uuid not null references auth.users(id) on delete cascade,
  weigh_date date not null,
  kg         numeric not null,
  primary key (user_id, weigh_date)
);

-- ── Row-Level Security: each user can only touch their own rows ──────────────

alter table public.profiles    enable row level security;
alter table public.plans       enable row level security;
alter table public.daily_logs  enable row level security;
alter table public.weights     enable row level security;

drop policy if exists "own profiles"   on public.profiles;
drop policy if exists "own plans"      on public.plans;
drop policy if exists "own daily_logs" on public.daily_logs;
drop policy if exists "own weights"    on public.weights;

create policy "own profiles"   on public.profiles
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own plans"      on public.plans
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own daily_logs" on public.daily_logs
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own weights"    on public.weights
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
