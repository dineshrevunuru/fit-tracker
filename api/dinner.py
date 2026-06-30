"""POST /api/dinner — build 2-3 dinners from remaining macros + on-hand ingredients (Claude proxy)."""
import os
import json
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler

MODEL = "claude-sonnet-4-6"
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


def build_user_text(data):
    rem = data.get("remaining") or {}
    kcal = int(rem.get("kcal") or 0)
    protein = int(rem.get("protein") or 0)
    ingredients = [str(x).strip() for x in (data.get("ingredients") or []) if str(x).strip()]
    pref = (data.get("preference") or "").strip() or "none stated"
    avoid = [str(x).strip() for x in (data.get("avoid") or []) if str(x).strip()]
    conditions = (data.get("conditions") or "").strip() or "none stated"
    return (
        "REMAINING TODAY: %d kcal, %d g protein.\n" % (kcal, protein) +
        "INGREDIENTS ON HAND: " + (", ".join(ingredients) if ingredients else "none specified") + "\n" +
        "DIETARY PREFERENCE: " + pref + "\n" +
        "STRICTLY AVOID: " + (", ".join(avoid) if avoid else "none") + "\n" +
        "HEALTH CONDITIONS: " + conditions + "\n\n" +
        "Return 2-3 dinner options as a single JSON object now."
    )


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
        if not (data.get("ingredients") or []):
            return self._json(400, {"error": "bad_request", "message": "Pick or type at least one ingredient."})
        obj, err = call_claude(DINNER_SYSTEM, build_user_text(data), 1500)
        if err:
            return self._json(err[1] if err[0] == "no_key" else 502,
                              {"error": err[0], "status": err[1], "message": err[2]})
        self._json(200, obj)
