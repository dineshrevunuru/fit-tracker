-- Fit Tracker — Phase 2 migration (Apple Watch active-calorie burn)
-- Run ONCE in your Supabase project: SQL Editor → New query → paste → Run. Safe to re-run.

-- Active Energy the user enters from their watch/app. When > 0, it is the
-- authoritative burn for the day (it already includes steps + workouts), so it
-- overrides the steps+workout estimate rather than adding to it.
alter table public.daily_logs add column if not exists active_kcal integer not null default 0;
