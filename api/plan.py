"""POST /api/plan — generate a full tailored plan from a person's profile (Claude proxy)."""
import os
import json
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler

MODEL = "claude-sonnet-4-6"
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


def call_claude(system, user_text, max_tokens):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None, ("no_key", 400, "ANTHROPIC_API_KEY not set on the server.")
    payload = json.dumps({
        "model": MODEL, "max_tokens": max_tokens, "system": system,
        "messages": [{"role": "user", "content": user_text}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=payload, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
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


class handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if not verify_user(self.headers):
            return self._json(401, {"error": "unauthorized", "message": "Sign in to use this feature."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 65536:
                return self._json(413, {"error": "too_large", "message": "Request too large."})
            data = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return self._json(400, {"error": "bad_request", "message": "Invalid request body."})
        profile = data.get("profile") or {}
        keys = data.get("exerciseKeys") or []
        if not profile:
            return self._json(400, {"error": "bad_request", "message": "Missing profile."})
        user_text = (
            "PERSON PROFILE (JSON):\n" + json.dumps(profile, ensure_ascii=False) +
            "\n\nALLOWED EXERCISE KEYS (use ONLY these for sessions[].exercises[].key):\n" +
            ", ".join(keys) +
            "\n\nReturn the tailored plan as a single JSON object now."
        )
        obj, err = call_claude(PLAN_SYSTEM, user_text, 4500)
        if err:
            return self._json(err[1] if err[0] == "no_key" else 502,
                              {"error": err[0], "status": err[1], "message": err[2]})
        self._json(200, obj)
