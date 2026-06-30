-- Fit Tracker — Phase 1 migration (food library + water tracker)
-- Run ONCE in your Supabase project: SQL Editor → New query → paste → Run. Safe to re-run.

-- Water: glasses logged per day
alter table public.daily_logs add column if not exists water integer not null default 0;

-- Workout calories actually burned (user-entered, pre-filled with an estimate)
alter table public.daily_logs add column if not exists workout_kcal integer not null default 0;

-- Personal food library (favorites + recents)
create table if not exists public.saved_foods (
  user_id    uuid not null references auth.users(id) on delete cascade,
  name       text not null,
  kcal       integer not null default 0,
  protein    integer not null default 0,
  uses       integer not null default 1,
  last_used  timestamptz not null default now(),
  primary key (user_id, name)
);

alter table public.saved_foods enable row level security;
drop policy if exists "own saved_foods" on public.saved_foods;
create policy "own saved_foods" on public.saved_foods
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
