#!/usr/bin/env python3
"""Fit Tracker local server.

Serves the static app AND proxies two AI calls to Claude so the API key never
touches the browser:
  POST /api/estimate  — estimate calories/protein from a food description
  POST /api/plan      — generate a full tailored plan from a person's profile

The key is read from ANTHROPIC_API_KEY (env) or a local git-ignored `.env`.

Run:  python3 server.py   (then open http://localhost:8137/tracker.html)
"""
import os
import json
import urllib.request
import urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8137"))
MODEL = "claude-sonnet-4-6"
MAX_BODY = 65536

ESTIMATE_SYSTEM = (
    "You estimate nutrition. Given a food description with amounts, estimate total "
    "calories and protein. Reply with ONLY a JSON object, no markdown or prose: "
    '{"name":"short label","kcal":number,"protein":number,'
    '"items":[{"food":"x","amount":"y","kcal":number,"protein":number}],'
    '"note":"short caveat or empty"}. '
    "Round kcal to nearest 5, protein to nearest 1. If amounts are vague, assume one "
    "typical serving and say so in note."
)

PLAN_SYSTEM = (
    "You are an expert fitness and nutrition coach. Given ONE person's profile, produce a "
    "complete, SAFE, tailored 6-week plan. Reply with ONLY a single JSON object — no markdown, "
    "no prose — matching exactly this schema:\n"
    "{\n"
    '  "person": "first name",\n'
    '  "summary": "1-2 sentence plain-language plan summary",\n'
    '  "analysis": "2-4 sentences: how you read THIS person - their situation, constraints, and the core problem to solve. Specific to their stats/goal/foods/conditions, never generic.",\n'
    '  "reasoning": "2-4 sentences: why the targets and program structure are what they are - BMR/deficit logic, split choice, food and supplement approach.",\n'
    '  "decisions": ["short concrete decision or tradeoff grounded in their profile", "another", "..."],\n'
    '  "avoid": [ {"item": "food/category to strictly avoid", "why": "short reason tied to their condition or goal"} ],\n'
    '  "prioritize": ["helpful food or nutrient to favor", "..."],\n'
    '  "targets": {"kcal": int, "protein": int, "carbs": int, "fat": int, '
    '"startWeight": number, "goalLow": number, "goalHigh": number, '
    '"weeklyChangeKg": "e.g. 0.5-0.7", "direction": "loss|gain|maintain", "waterL": number},\n'
    '  "ladder": [ {"wk":1,"burn":"200-250","steps":7000}, ... exactly 6 entries wk 1..6 ],\n'
    '  "split": [7 strings for Mon..Sun, e.g. "Lower body","Upper · push","Conditioning + core","Lower body","Upper · pull","Conditioning + core","Rest"],\n'
    '  "sessions": [ 7 objects aligned to split (index 0=Mon .. 6=Sun): '
    '{"title": string, "cardio": string-or-null, "exercises": [ {"key": one-of-allowed-keys, "reps": "3 × 10-12"} ]} ],\n'
    '  "foods": {"morning":[{"n":name,"k":kcal,"p":protein,"d":"weighed ingredients"}], "snacks":[...], "dinner":[...]},\n'
    '  "supplements": [ {"name": string, "timing": string, "note": string} ],\n'
    '  "notes": "personalization + safety notes, 1-3 sentences"\n'
    "}\n\n"
    "RULES:\n"
    "- Compute targets with Mifflin-St Jeor BMR and the person's activity level. Keep weekly weight "
    "change within a SAFE band (0.25-1.0 kg/week for loss; ~0.25-0.5 kg/week for gain). Protein "
    "~1.6-2.2 g/kg bodyweight.\n"
    "- For sessions[].exercises[].key, use ONLY keys from the ALLOWED list given in the user message. "
    "Pick the most appropriate available exercises for each day. A Rest day has an empty exercises array.\n"
    "- Respect the person's dietary preference, foods they like, foods to avoid, and any restrictions in "
    "the foods library. Give brief weighed portions in 'd' (max 6 words). Provide EXACTLY 4 morning, 4 snack, and 3 dinner options.\n"
    "- Build supplement timing around what they already take; never recommend anything contraindicated by "
    "stated health conditions. If a stated condition warrants medical clearance, say so in notes.\n"
    "- The ladder should ramp gently for a beginner and match their available training days.\n"
    "- Populate analysis, reasoning, and decisions grounded in THIS person's specifics (goal, body stats, foods, conditions, routine) - never generic boilerplate.\n"
    "- Keep the WHOLE response compact for speed (critical to finish in time): analysis and reasoning 2 sentences each; decisions 3-4 short items; terse food descriptions.\n"
    "- If health conditions are stated, set 'avoid' (3-4 foods to STRICTLY avoid, condition-grounded, 'why' MAX 7 words) and 'prioritize' (4 helpful foods, terse: name + 2-3 word reason). If no conditions, base 'avoid' on the goal briefly. Informational only, NOT medical advice.\n"
    "- Set targets.waterL: a daily water target in LITERS sized to THIS person (~30-40 ml/kg bodyweight, plus ~0.5-1 L on training days, adjusted for their diet, climate, and activity). Keep it in a safe adult range (about 2-4 L) and round to one decimal. If a condition makes high fluid intake risky (e.g. CKD, heart failure), be conservative and note it in 'notes'.\n"
    "- Output valid JSON only."
)

DINNER_SYSTEM = (
    "You are a practical nutrition coach building ONE evening's dinner. Given the person's REMAINING "
    "calorie and protein budget for the day, the ingredients they have on hand, their dietary preference, "
    "a STRICT avoid list, and any health conditions, propose 2-3 realistic dinners cooked mostly from those "
    "ingredients. Reply with ONLY a JSON object, no markdown or prose:\n"
    '{"options":[{"name":"short dish name","kcal":int,"protein":int,'
    '"ingredients":[{"food":"x","amount":"weighed, e.g. 150 g"}],"steps":["short step","..."],'
    '"note":"short caveat or empty"}],'
    '"conflicts":["any on-hand ingredient that clashes with the avoid list or a condition, 5-7 word reason"],'
    '"tip":"one short coaching line"}\n\n'
    "RULES:\n"
    "- Each option's kcal MUST be at or under the remaining kcal budget (slightly under is good; NEVER exceed it).\n"
    "- SAFETY OVERRIDES MACROS: health conditions and the avoid list ALWAYS take priority over hitting the protein "
    "target. Push protein toward the remaining protein target ONLY when no stated condition limits protein or another "
    "nutrient. If a condition restricts a nutrient (kidney disease/CKD -> limit protein, phosphorus, potassium; liver "
    "disease -> limit protein; hypertension -> limit sodium; heart failure -> limit sodium/fluid; pregnancy/diabetes -> "
    "conservative guidance), staying WELL WITHIN that conservative limit overrides the macro target -- it is correct and "
    "expected for protein to land BELOW the remaining target in those cases.\n"
    "- Use mainly the provided ingredients; you may add only common staples (oil, spices, salt, basic condiments). "
    "Do NOT introduce major new foods they did not list.\n"
    "- NEVER include anything on the avoid list. When a stated condition makes a provided ingredient risky (e.g. "
    "high-phosphorus dairy like paneer in CKD, high-sodium foods in hypertension, high-protein meats in renal/liver "
    "disease), EXCLUDE that ingredient and list it in 'conflicts' with a short reason -- do NOT serve it behind a "
    "'small portion' hedge, and never make a condition-restricted food the centerpiece of a dish.\n"
    "- For any condition needing medical limits (kidney/liver disease, pregnancy, diabetes, heart failure), lead with "
    "the MOST CONSERVATIVE option first and include a clear 'Informational, not medical advice -- follow the limits your "
    "doctor set' note.\n"
    "- If a SEVERE allergy is stated, explicitly name safe substitutes instead of generic terms (e.g. 'neutral vegetable "
    "oil, never peanut or nut oil' rather than just 'oil'), so an allergic person is never exposed via an ambiguous "
    "ingredient.\n"
    "- Respect the dietary preference strictly (e.g. pure vegetarian = no meat, fish, or egg).\n"
    "- Give 2-3 genuinely different options. Steps: 2-4 short lines each. Keep the whole reply compact.\n"
    "- Informational only, NOT medical advice.\n"
    "- Output valid JSON only."
)


def load_dotenv():
    path = os.path.join(HERE, ".env")
    if not os.path.exists(path):
        return
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def call_claude(system, user_text, max_tokens):
    """Returns (obj, None) on success or (None, (error_code, status, message))."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None, ("no_key", 400, "ANTHROPIC_API_KEY not set. Add it to data/personal/.env and restart server.py.")
    payload = json.dumps({
        "model": MODEL, "max_tokens": max_tokens, "system": system,
        "messages": [{"role": "user", "content": user_text}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=payload, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            api = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        msg = ""
        try:
            msg = json.loads(e.read()).get("error", {}).get("message", "")
        except Exception:
            pass
        return None, ("api_error", e.code, msg or ("Claude API error " + str(e.code)))
    except Exception:
        return None, ("network", 502, "Could not reach the Claude API.")
    out = "".join(b.get("text", "") for b in api.get("content", [])).strip()
    if out.startswith("```"):
        out = out.strip("`")
        if out[:4].lower() == "json":
            out = out[4:]
    try:
        start, end = out.find("{"), out.rfind("}")
        return json.loads(out[start:end + 1]), None
    except Exception:
        return None, ("parse", 502, "Model did not return valid JSON.")


def verify_user(headers):
    """True only if the request carries a valid Supabase session token."""
    auth = headers.get("Authorization") or ""
    token = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
    base = os.environ.get("SUPABASE_URL", "")
    anon = os.environ.get("SUPABASE_ANON_KEY", "")
    if not token or not base or not anon:
        return False
    req = urllib.request.Request(
        base.rstrip("/") + "/auth/v1/user",
        headers={"Authorization": "Bearer " + token, "apikey": anon})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return bool(json.loads(r.read()).get("id"))
    except Exception:
        return False


class Handler(SimpleHTTPRequestHandler):
    def _send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def _blocked(path):
        """Block dotfiles (.env), source, and any path escaping this folder."""
        rel = os.path.normpath(path.lstrip("/"))
        base = os.path.basename(rel)
        if rel.startswith("..") or os.path.isabs(rel) or base.startswith(".") or base.endswith(".py"):
            return True
        full = os.path.normpath(os.path.join(HERE, rel))
        return not (full == HERE or full.startswith(HERE + os.sep))

    def _read_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY:
            self._send_json(413, {"error": "too_large", "message": "Request too large."})
            return None
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self._send_json(400, {"error": "bad_request", "message": "Invalid request body."})
            return None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/status":
            self._send_json(200, {"hasKey": bool(os.environ.get("ANTHROPIC_API_KEY")), "model": MODEL})
            return
        if path == "/api/config":
            # Public-safe client config (anon/publishable key is meant for the browser; RLS protects data).
            self._send_json(200, {
                "supabaseUrl": os.environ.get("SUPABASE_URL", ""),
                "supabaseAnonKey": os.environ.get("SUPABASE_ANON_KEY", ""),
            })
            return
        if path in ("/", ""):
            self.send_response(302)
            self.send_header("Location", "/tracker.html")
            self.end_headers()
            return
        if self._blocked(path):
            self._send_json(403, {"error": "forbidden"})
            return
        super().do_GET()

    def do_POST(self):
        path = self.path.split("?")[0]
        if path in ("/api/estimate", "/api/plan", "/api/dinner") and not verify_user(self.headers):
            self._send_json(401, {"error": "unauthorized", "message": "Sign in to use this feature."})
            return
        if path == "/api/estimate":
            data = self._read_body()
            if data is None:
                return
            text = (data.get("text") or "").strip()
            if not text:
                self._send_json(400, {"error": "bad_request", "message": "Empty food description."})
                return
            obj, err = call_claude(ESTIMATE_SYSTEM, text, 700)
            if err:
                self._send_json(err[1] if err[0] == "no_key" else 502, {"error": err[0], "status": err[1], "message": err[2]})
                return
            self._send_json(200, obj)
            return

        if path == "/api/plan":
            data = self._read_body()
            if data is None:
                return
            profile = data.get("profile") or {}
            keys = data.get("exerciseKeys") or []
            if not profile:
                self._send_json(400, {"error": "bad_request", "message": "Missing profile."})
                return
            user_text = (
                "PERSON PROFILE (JSON):\n" + json.dumps(profile, ensure_ascii=False) +
                "\n\nALLOWED EXERCISE KEYS (use ONLY these for sessions[].exercises[].key):\n" +
                ", ".join(keys) +
                "\n\nReturn the tailored plan as a single JSON object now."
            )
            obj, err = call_claude(PLAN_SYSTEM, user_text, 4500)
            if err:
                self._send_json(err[1] if err[0] == "no_key" else 502, {"error": err[0], "status": err[1], "message": err[2]})
                return
            self._send_json(200, obj)
            return

        if path == "/api/dinner":
            data = self._read_body()
            if data is None:
                return
            if not (data.get("ingredients") or []):
                self._send_json(400, {"error": "bad_request", "message": "Pick or type at least one ingredient."})
                return
            rem = data.get("remaining") or {}
            ingredients = [str(x).strip() for x in (data.get("ingredients") or []) if str(x).strip()]
            avoid = [str(x).strip() for x in (data.get("avoid") or []) if str(x).strip()]
            user_text = (
                "REMAINING TODAY: %d kcal, %d g protein.\n" % (int(rem.get("kcal") or 0), int(rem.get("protein") or 0)) +
                "INGREDIENTS ON HAND: " + (", ".join(ingredients) if ingredients else "none specified") + "\n" +
                "DIETARY PREFERENCE: " + ((data.get("preference") or "").strip() or "none stated") + "\n" +
                "STRICTLY AVOID: " + (", ".join(avoid) if avoid else "none") + "\n" +
                "HEALTH CONDITIONS: " + ((data.get("conditions") or "").strip() or "none stated") + "\n\n" +
                "Return 2-3 dinner options as a single JSON object now."
            )
            obj, err = call_claude(DINNER_SYSTEM, user_text, 1500)
            if err:
                self._send_json(err[1] if err[0] == "no_key" else 502, {"error": err[0], "status": err[1], "message": err[2]})
                return
            self._send_json(200, obj)
            return

        self._send_json(404, {"error": "not_found"})

    def log_message(self, *args):
        pass  # never log request bodies/headers (could include the key)


if __name__ == "__main__":
    os.chdir(HERE)
    load_dotenv()
    has = bool(os.environ.get("ANTHROPIC_API_KEY"))
    print("Fit Tracker → http://localhost:%d/tracker.html" % PORT)
    print("AI key from env: %s" % ("yes" if has else "NO — set ANTHROPIC_API_KEY in data/personal/.env"))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
