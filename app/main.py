from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import httpx, json, re

app = FastAPI(title="AI Ticket Analyzer", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════════════════════
#  GET /health
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/health")
def health():
    return {"status": "healthy", "ollama": "connected"}


# ══════════════════════════════════════════════════════════════════════════════
#  POST /api/v1/analyze
#  Utilisé par AIService.analyserEtCreerSousTickets() → crée SousTickets
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/v1/analyze")
async def analyze(ticket: Optional[dict] = None):
    if ticket is None:
        ticket = {}

    title = ticket.get("title", "")
    description = ticket.get("description", "")

    prompt = f"""Analyse ce ticket IT et retourne un JSON.

TICKET:
Titre: {title}
Description: {description}

INSTRUCTIONS:
1. Identifie les systèmes impactés parmi: CRM, SAP, Billing, Authentication, Mobile App, Website, Reporting
2. Ecris un vrai résumé du problème en français
3. Identifie la vraie cause racine en français
4. Crée un sous-ticket par système détecté

FORMAT JSON (retourne UNIQUEMENT le JSON, pas de texte avant ou après):
{{"summary":"<vrai résumé du problème>","systems_detected":["<système1>","<système2>"],"root_cause":"<vraie cause racine>","technical_tickets":[{{"system":"<système>","title":"<action à faire>","description":"<étapes concrètes>","priority":"<LOW|MEDIUM|HIGH|CRITICAL>","suggested_team":"<SAP Team|CRM Team|Billing Team|Security Team|Mobile Team|Web Team|IT Support>"}}]}}"""

    try:
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3.2:latest",
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": 1000,
                        "num_ctx": 2048
                    }
                }
            )

            data = response.json()
            raw = data.get("response", "")

            if not raw or raw.strip() == "":
                return {"success": False, "error": "Ollama a retourné une réponse vide"}

            raw = raw.strip()
            raw = re.sub(r'```json|```', '', raw).strip()

            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                json_str = match.group()
                try:
                    result = json.loads(json_str)
                except json.JSONDecodeError:
                    json_str = repair_json(json_str)
                    try:
                        result = json.loads(json_str)
                    except Exception:
                        return {
                            "success": False,
                            "error": "JSON invalide après réparation",
                            "raw": raw[:500]
                        }

                result["success"] = True
                result["processing_time_ms"] = 0
                return result
            else:
                return {
                    "success": False,
                    "error": "Aucun JSON trouvé dans la réponse Ollama",
                    "raw": raw[:500]
                }

    except httpx.TimeoutException:
        return {"success": False, "error": "Timeout — Ollama a pris trop de temps"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════════════
#  POST /api/v1/analyze-text
#  Utilisé par AIService.analyze(prompt) → génère les Tâches d'un SousTicket
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/v1/analyze-text")
async def analyze_text(body: Optional[dict] = None):
    if body is None:
        body = {}

    prompt = body.get("prompt", "")
    if not prompt:
        return {"result": "Prompt vide reçu."}

    try:
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3.2:latest",
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": 800,
                        "num_ctx": 2048
                    }
                }
            )

            data = response.json()
            raw = data.get("response", "").strip()

            if not raw:
                return {"result": "Ollama a retourné une réponse vide."}

            return {"result": raw}

    except httpx.TimeoutException:
        return {"result": "Timeout — Ollama a pris trop de temps."}
    except Exception as e:
        return {"result": f"Erreur: {str(e)}"}


# ══════════════════════════════════════════════════════════════════════════════
#  Utilitaire : répare un JSON mal fermé
# ══════════════════════════════════════════════════════════════════════════════

def repair_json(s: str) -> str:
    if s.count('"') % 2 != 0:
        s += '"'
    open_braces = s.count('{') - s.count('}')
    open_brackets = s.count('[') - s.count(']')
    s += ']' * open_brackets
    s += '}' * open_braces
    return s