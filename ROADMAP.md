# Fit Tracker — Scope & Roadmap

**Author:** ARIA · **Date:** 2026-06-29 · **Status:** Phase 1 ✅ shipped · Phase 2 in progress (Dinner Solver ✅ shipped + safety-audited)

## Progress log
- **Phase 1 — COMPLETE & LIVE:** food library (one-tap re-log), calories-burned + net-energy, water tracker (now in **liters**, third intake ring, target from diet+exercise plan), strict-avoid list in plans. Infra: Vercel Hobby `maxDuration` raised 60→**300s** (Fluid Compute) — no Pro plan needed.
- **Phase 2 — IN PROGRESS:**
  - **Dinner Solver ✅ shipped (2026-06-29):** remaining-macros → AI dinner from on-hand ingredients, one-tap log. Passed a Full safety gate via an adversarial audit (5 hostile condition profiles); fixed a CKD over-protein leak before final ship. **Safety rule encoded: conditions/avoid-list override macro targets.**
  - **Next:** real-time conflict flags (live warnings as you log), day-specific fueling.

---

## 0. The discipline (why this won't die)

Fitness apps don't die from too few features — they die when the **daily return loop breaks**. So every item below must serve one of two pillars. If it serves neither, it's cut.

- **Pillar A — The Personalization Moat.** A plan tailored to *your* body, goals, conditions, and foods is the thing competitors can't copy. Deepening it is our differentiation.
- **Pillar B — The Habit Loop (Hooked).** Nir Eyal's model: **Trigger → Action → Variable Reward → Investment.** A product becomes a habit only when that loop completes daily and tightens over time.

**Rule:** No feature ships unless it (a) deepens personalization, or (b) strengthens a stage of the Hook loop. Everything else waits.

---

## 1. The Hook loop, mapped to *this* app (and its gaps)

| Stage | What it means | Where we are | Gap |
|---|---|---|---|
| **Trigger** | Internal (emotion/routine) + external (a nudge) | Internal only (the 7 PM "what do I eat", morning "what's today") | **No external trigger at all** — nothing pulls users back. This is the #1 survival risk. |
| **Action** | The simplest behavior before reward (B = Motivation × Ability × Trigger) | Log meal / steps / workout, weigh-in | Logging has **friction** — re-typing the same foods daily kills it |
| **Variable Reward** | Unpredictable reward (Tribe / Hunt / Self) | Streak, closing rings, confetti | Rewards are **predictable** — Hooked says variability is what sustains craving |
| **Investment** | User stores value that loads the next trigger & improves the app | Logs, weigh-ins, the plan | Logged data **isn't fed back** — the plan never gets smarter from it |

**Read:** the front door (onboarding → AI plan) is excellent. The *daily loop* is where the work is — and it's exactly where habit lives.

---

## 2. The Personalization Moat — your "customization to user-specific needs"

This is your real edge, and where your medical-condition / strict-avoid instinct is dead right. Three layers:

1. **Condition- & goal-aware planning.** The plan generator already takes free-text health notes. Extend it to emit a **strict-avoid list** grounded in stated conditions — e.g. diabetes/PCOS → high-GI foods; hypertension → high-sodium; reflux → triggers; CKD → high-protein caution; allergies → hard excludes. Plus *prioritize* foods that help (e.g. high-fiber, low-GI for insulin resistance).
2. **Real-time guardrails.** When a user logs or AI-estimates a food, flag conflicts live: *"High sodium — you flagged high BP"* or *"Contains lactose — you marked sensitive."* This turns personalization into a **trust signal** felt every day (a Hooked *reward of self*).
3. **Adaptive learning.** Every 1–2 weeks, re-read their logs + weight trend and **adjust targets** — *"You've averaged 1,400 kcal and lost 0.4 kg/wk; nudging to 1,300."* The more they invest, the smarter it gets → switching becomes costly.

> ⚠️ **Safety guardrail (non-negotiable):** all condition logic is *informational, conservative, and "not medical advice — consult your doctor,"* especially for CKD/diabetes/pregnancy. We assist, we don't prescribe.

---

## 3. Your 5 features + my additions — evaluated, not just listed

| # | Feature | Hook stage | Impact | Effort | Verdict |
|---|---|---|---|---|---|
| 1 | **AI custom food + "frequently eaten" library** (save once, re-log in 1 tap) | Action ↓friction + Investment | High | Med | **Phase 1** |
| 5 | **Calories-burned + net energy** (intake − burn, from workout + steps) | Variable Reward (the math closes) | High | Med | **Phase 1** |
| 3 | **Water intake** (calculator + ring to fill) | Action + Reward | Med | Low | **Phase 1 (quick win)** |
| — | **Strict-avoid list in the plan** (condition/goal-aware) | Moat | High | Low–Med | **Phase 1 (cheap moat win)** |
| A | **Real-time food conflict flags** (sodium/GI/allergens vs *your* conditions) | Moat + Reward of self | High | Med | **Phase 2** |
| 2 | **"Dinner Solver"** — pick ingredients → AI builds a meal from your *remaining* macros | internal **Trigger** + Variable Reward (hunt) | **Very high** | Med | **Phase 2 (flagship)** |
| 4 | **Day-specific fueling** — today's session → what to eat & when to hit it | Reward + Moat | High | High | **Phase 2** |
| B | **Reminders** (email → web push) — the missing external trigger | **Trigger** | **Very high** | High | **Phase 3** |
| C | **Variable AI coach insight** (a fresh, personalized daily win/nudge) | **Variable Reward** | High | Med | **Phase 3** |
| D | **Adaptive re-planning** (targets adjust from your logs) | **Investment** payoff | High | Med | **Phase 3** |

---

## 4. The phased roadmap (each phase is a coherent loop upgrade)

### Phase 1 — *Make the daily loop effortless & complete*
**Goal:** lower the cost of logging to near-zero and make the daily reward whole.
- **Food library** (favorites + recents): your AI custom food, saved, one-tap re-log. *(your #1)*
- **Calories burned + net energy ring**: workout + steps → burn; show intake − burn. *(your #5)*
- **Water tracker**: target from weight/activity, a third ring to close. *(your #3)*
- **Strict-avoid list** generated into every plan + shown on Profile. *(moat, cheap)*

*Why first:* you can't form a habit around a chore. Frictionless action + a complete daily picture is the prerequisite for everything else. ~1–1.5 build cycles.

### Phase 2 — *The personalization that makes it irreplaceable*
**Goal:** turn the app into a daily decision-maker only *this* app can be.
- **Real-time conflict flags** against the user's conditions. *(my A)*
- **Dinner Solver** — the flagship: at 6 PM you have 600 kcal / 40 g left, you tick "paneer, spinach, sourdough," it returns 2–3 things to make. *(your #2 — solves a real daily pain = the internal trigger)*
- **Day-specific fueling** — ties workout + nutrition together. *(your #4)*

*Why second:* this is the moat and the **daily variable reward**. The Dinner Solver alone could be the reason people open the app every evening.

### Phase 3 — *The habit engine (Hooked, fully assembled)*
**Goal:** pull users back and make the loop tighten over time.
- **Reminders** — start with **email** (simple), graduate to **web push** (PWA; note: iOS needs "Add to Home Screen"). The external trigger that closes the loop. *(my B)*
- **Variable AI coach** — one fresh, specific, personalized line a day (not a static streak). *(my C)*
- **Adaptive re-planning** — the investment payoff that compounds loyalty. *(my D)*

*Why last:* triggers before a smooth, rewarding loop just annoy. Build the loop, *then* trigger it.

---

## 5. What I'd deliberately cut or defer (discipline)
- **Social / leaderboards** (Hooked's "tribe" reward): powerful but heavy, and off-brand for a calm personal tool. Defer.
- **Barcode scanning / huge food DB**: the AI logger already covers arbitrary foods. Not worth the maintenance. Cut for now.
- **Points / badges / levels**: clashes with the Stoic restraint we chose and gives shallow, short-lived reward. Cut.

---

## 6. Recommendation
Start **Phase 1** — it's the highest ROI (makes the loop actually *work*) and includes the cheap moat win (strict-avoid list). Then go straight to the **Dinner Solver** as the flagship differentiator. Treat **reminders** as the single most important Phase-3 item — it's what converts a good tool into a daily habit.

*Each phase ships and is verified before the next. Nothing here ships unless it serves the moat or the loop.*
