# Fit Tracker

A personalized AI fitness app. You complete a short onboarding (body stats, goals, foods you like, supplements, health conditions, training access), and Claude generates a **tailored 6-week plan** — calorie/protein targets, a weekly training split, weighed food options, and a condition-aware "strictly avoid" list. From there it's a calm daily tracker: log meals (with AI calorie estimation), steps, water, and weight, and let the app close your rings.

**Live:** https://fit-tracker-flax.vercel.app

> ⚠️ Informational only — **not medical advice.** All nutrition and condition logic is conservative and assistive; follow the limits your doctor sets.

---

## Why it exists

It started as one person's 45-day fat-loss plan, then got generalized so anyone can use it. The design goal: a fitness app that survives past week one. Most don't — they die when the **daily return loop** breaks. So the build is disciplined around two pillars:

- **A personalization moat** — a plan tailored to *your* body, goals, conditions, and foods is the thing a generic app can't copy.
- **A habit loop** (Nir Eyal's *Hooked*: Trigger → Action → Variable Reward → Investment) — every feature has to lower the cost of the daily action or strengthen the reward.

See [ROADMAP.md](ROADMAP.md) for the full reasoning and phased plan.

## Features

- **AI plan generation** — onboarding profile → a complete, safe, tailored plan (Mifflin–St Jeor targets, training split, weighed foods, supplements, and a strict-avoid list grounded in stated conditions).
- **AI calorie/protein estimation** — describe a meal in plain language ("2 boiled eggs, 1 slice sourdough, ¼ avocado") and get an itemized estimate.
- **Dinner Solver** — at dinner time it computes your *remaining* macros, you tap what's in your kitchen, and Claude returns 2–3 dinners that fit the budget — respecting your avoid-list, diet, and conditions. (Hardened against unsafe suggestions: **safety overrides macro targets** — e.g. it won't push a high-protein meal on someone who flagged kidney disease.)
- **Personal food library** — save once, re-log in one tap.
- **Daily tracker** — meals, steps, water (in liters, target sized to your plan), workout calories, and quick weigh-ins, all closing progress rings.
- **Profile** — every onboarding input is stored and editable, alongside Claude's analysis, reasoning, and decisions for your plan.

## Architecture

```
Browser (tracker.html, vanilla JS SPA)
   │  Supabase session JWT on every request
   ▼
/api/*  (Python serverless functions on Vercel)
   ├─ config    → public client config (Supabase URL + anon key)
   ├─ status    → is the AI key configured?
   ├─ estimate  → Claude: meal → calories/protein
   ├─ plan      → Claude: profile → full tailored plan
   └─ dinner    → Claude: remaining macros + on-hand ingredients → dinners
   │  ANTHROPIC_API_KEY (server-side only — never reaches the browser)
   ▼
Anthropic API (claude-sonnet-4-6)   +   Supabase (Auth + Postgres + RLS)
```

Design decisions worth calling out:

- **The AI key never touches the browser.** All Claude calls go through a thin server-side proxy. The proxy is **auth-gated** — it verifies the caller's Supabase session token against `/auth/v1/user` before spending the key, so only signed-in users can invoke it.
- **Supabase Auth + Row-Level Security.** Email/password auth; every table is `auth.uid() = user_id`, so a user can only ever read/write their own data. The Supabase URL and anon (publishable) key are public by design — RLS is what protects the data.
- **One file, no build step.** The frontend is a single `tracker.html` — vanilla JS, no framework or bundler — in a restrained monochrome ("Stoic") design language with [Motion](https://motion.dev) micro-interactions and `prefers-reduced-motion` honored.
- **Safety guardrails in the prompts.** Condition logic is conservative and informational; the Dinner Solver was validated with an adversarial test suite (vegetarian handed meat, diabetic handed high-GI carbs, severe allergy, CKD, zero-budget) to confirm it excludes — not just flags — contraindicated foods.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Single-file vanilla-JS SPA, Motion animations |
| Backend | Python serverless functions (Vercel) |
| AI | Anthropic Claude (`claude-sonnet-4-6`) |
| Auth + DB | Supabase (Postgres, Row-Level Security) |
| Hosting | Vercel (Hobby, Fluid Compute for long AI calls) |

## Run it locally

1. **Supabase:** create a project, then run `supabase/schema.sql` and `supabase/phase1.sql` in the SQL editor.
2. **Env:** `cp .env.example .env` and fill in your `ANTHROPIC_API_KEY` and your project's `SUPABASE_URL` / `SUPABASE_ANON_KEY`.
3. **Serve:** `python3 server.py` → open http://localhost:8137/tracker.html

The local `server.py` serves the static app and proxies the same `/api/*` calls as production, reading the key from `.env`.

## Deploy

Hosted on Vercel. The Python functions live in `api/`; `vercel.json` raises the plan endpoint's `maxDuration` (Fluid Compute) so longer AI generations complete on the free tier. Set `ANTHROPIC_API_KEY`, `SUPABASE_URL`, and `SUPABASE_ANON_KEY` as project environment variables.

## License

Personal project, shared for reference. Not affiliated with Anthropic or Supabase.
