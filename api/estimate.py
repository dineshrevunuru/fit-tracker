"""POST /api/estimate — estimate calories/protein from a food description (Claude proxy)."""
import os
import json
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler

MODEL = "claude-sonnet-4-6"
ESTIMATE_SYSTEM = (
    "You estimate nutrition. Given a food description with amounts, estimate total "
    "calories and protein. Reply with ONLY a JSON object, no markdown or prose: "
    '{"name":"short label","kcal":number,"protein":number,'
    '"items":[{"food":"x","amount":"y","kcal":number,"protein":number}],'
    '"note":"short caveat or empty"}. '
    "Round kcal to nearest 5, protein to nearest 1. If amounts are vague, assume one "
    "typical serving and say so in note."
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
            text = (data.get("text") or "").strip()
        except Exception:
            return self._json(400, {"error": "bad_request", "message": "Invalid request body."})
        if not text:
            return self._json(400, {"error": "bad_request", "message": "Empty food description."})
        obj, err = call_claude(ESTIMATE_SYSTEM, text, 700)
        if err:
            return self._json(err[1] if err[0] == "no_key" else 502,
                              {"error": err[0], "status": err[1], "message": err[2]})
        self._json(200, obj)
