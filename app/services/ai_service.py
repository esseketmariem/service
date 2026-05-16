"""
╔══════════════════════════════════════════════════════════════╗
║           TICKET ANALYZER AI — Service IA Principal          ║
║           Communication Ollama + Prompt Engineering          ║
║           Extraction JSON + Génération tickets techniques    ║
╚══════════════════════════════════════════════════════════════╝

Ce service est le cœur du microservice IA :
  1. Construit un prompt structuré (prompt engineering)
  2. Appelle Ollama via HTTP (modèle Llama3:8b)
  3. Extrait et valide le JSON retourné
  4. Génère les tickets techniques par système détecté
  5. Gère toutes les erreurs avec robustesse
"""

import httpx
import json
import re
import logging
import time
from typing import Optional, List, Dict, Any

from app.core.config import settings
from app.models.ticket import (
    TicketRequest,
    AIAnalysisResult,
    AnalyzeResponse,
    TechnicalTicket,
    TicketPriority
)

# ─── Configuration du logger ──────────────────────────────────────────────────
logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  PROMPT ENGINEERING
# ══════════════════════════════════════════════════════════════════════════════

def build_analysis_prompt(title: str, description: str) -> str:
    """
    Construit un prompt d'ingénierie optimisé pour Llama3.

    Techniques utilisées :
      - Role prompting : "Tu es un expert..."
      - Few-shot : exemples inclus dans le prompt
      - Output formatting : format JSON strict imposé
      - Contraintes claires : liste fermée de systèmes
      - Chain of thought : instructions étape par étape

    Args:
        title: Titre du ticket métier
        description: Description détaillée du ticket

    Returns:
        Prompt complet prêt à envoyer à Ollama
    """

    systems_list = "\n".join([f"  - {s}" for s in settings.KNOWN_SYSTEMS])

    prompt = f"""Tu es un expert en analyse de tickets IT et en gestion des systèmes d'information d'entreprise.

Ta mission est d'analyser un ticket métier et de retourner une analyse structurée en JSON.

### SYSTÈMES DISPONIBLES (utilise UNIQUEMENT ces noms exacts) :
{systems_list}

### TICKET À ANALYSER :
Titre : {title}
Description : {description}

### INSTRUCTIONS :
1. Lis attentivement le titre et la description
2. Identifie TOUS les systèmes impactés parmi la liste ci-dessus (0 à N systèmes)
3. Rédige un résumé clair et professionnel en français (2-3 phrases)
4. Identifie la cause probable du problème si possible
5. Suggère une priorité : LOW, MEDIUM, HIGH, ou CRITICAL

### RÈGLES IMPORTANTES :
- Réponds UNIQUEMENT avec le JSON, sans texte avant ou après
- N'invente PAS de systèmes hors de la liste fournie
- Le champ "systems" doit être un tableau (peut être vide [])
- Utilise les noms EXACTS des systèmes (respecte la casse)
- Le résumé doit être en français

### FORMAT DE RÉPONSE (JSON strict) :
{{
  "summary": "Résumé professionnel du problème en 2-3 phrases",
  "systems": ["Système1", "Système2"],
  "root_cause": "Cause probable du problème ou null si inconnue",
  "suggested_priority": "HIGH"
}}

### EXEMPLES :

Ticket : "Impossible de se connecter au CRM depuis ce matin"
Réponse :
{{
  "summary": "Problème d'accès au système CRM empêchant les utilisateurs de se connecter. L'incident survient depuis ce matin et affecte potentiellement l'ensemble des utilisateurs.",
  "systems": ["CRM", "Authentication"],
  "root_cause": "Probable dysfonctionnement du service d'authentification ou expiration des certificats",
  "suggested_priority": "HIGH"
}}

Ticket : "Les rapports mensuels ne se génèrent plus et SAP affiche des erreurs"
Réponse :
{{
  "summary": "Anomalie dans la génération des rapports mensuels couplée à des erreurs SAP. Le problème impacte la production des rapports et la communication avec SAP.",
  "systems": ["SAP", "Reporting"],
  "root_cause": "Rupture de flux de données entre SAP et le module de reporting",
  "suggested_priority": "MEDIUM"
}}

Maintenant, analyse le ticket fourni et retourne UNIQUEMENT le JSON :"""

    return prompt


# ══════════════════════════════════════════════════════════════════════════════
#  COMMUNICATION OLLAMA
# ══════════════════════════════════════════════════════════════════════════════

async def call_ollama(prompt: str) -> str:
    """
    Appel HTTP asynchrone vers le serveur Ollama local.

    Utilise httpx.AsyncClient pour des performances optimales
    avec FastAPI (non-blocking I/O).

    Args:
        prompt: Le prompt complet à envoyer au modèle

    Returns:
        La réponse brute générée par Llama3

    Raises:
        ConnectionError: Si Ollama n'est pas accessible
        TimeoutError: Si la réponse dépasse le timeout configuré
        RuntimeError: Pour toute autre erreur Ollama
    """
    url = f"{settings.OLLAMA_BASE_URL}/api/generate"

    payload = {
        "model": settings.OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,          # Réponse complète d'un coup (pas de streaming)
        "options": {
            "temperature": settings.LLM_TEMPERATURE,
            "top_p": settings.LLM_TOP_P,
            "top_k": settings.LLM_TOP_K,
            "num_predict": settings.OLLAMA_MAX_TOKENS,
        }
    }

    logger.info(f"📡 Appel Ollama | Modèle: {settings.OLLAMA_MODEL} | URL: {url}")

    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()

            data = response.json()
            raw_response = data.get("response", "")

            logger.info(f"✅ Ollama a répondu | Tokens générés: {data.get('eval_count', 'N/A')}")
            logger.debug(f"Réponse brute Ollama:\n{raw_response}")

            return raw_response

    except httpx.ConnectError:
        logger.error("❌ Connexion Ollama impossible. Vérifiez qu'Ollama est lancé (ollama serve)")
        raise ConnectionError(
            "Ollama n'est pas accessible. "
            "Assurez-vous qu'Ollama est lancé avec la commande : ollama serve"
        )
    except httpx.TimeoutException:
        logger.error(f"⏱️ Timeout Ollama après {settings.OLLAMA_TIMEOUT}s")
        raise TimeoutError(
            f"Ollama n'a pas répondu dans le délai imparti ({settings.OLLAMA_TIMEOUT}s). "
            "Le modèle est peut-être en cours de chargement."
        )
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ Erreur HTTP Ollama: {e.response.status_code} - {e.response.text}")
        raise RuntimeError(f"Erreur Ollama HTTP {e.response.status_code}: {e.response.text}")
    except Exception as e:
        logger.error(f"❌ Erreur inattendue Ollama: {type(e).__name__}: {str(e)}")
        raise RuntimeError(f"Erreur lors de l'appel Ollama: {str(e)}")


# ══════════════════════════════════════════════════════════════════════════════
#  EXTRACTION ET NETTOYAGE JSON
# ══════════════════════════════════════════════════════════════════════════════

def extract_json_from_response(raw_response: str) -> AIAnalysisResult:
    """
    Extrait et valide le JSON depuis la réponse brute de Llama3.

    Stratégie multi-niveaux pour gérer les cas où le LLM
    ne respecte pas parfaitement le format demandé :

    Niveau 1 : Parser directement la réponse
    Niveau 2 : Extraire le JSON avec regex (entre accolades)
    Niveau 3 : Chercher les blocs ```json ... ```
    Niveau 4 : Fallback avec extraction partielle

    Args:
        raw_response: Texte brut retourné par Ollama

    Returns:
        AIAnalysisResult validé par Pydantic

    Raises:
        ValueError: Si aucune extraction JSON valide n'est possible
    """

    logger.debug(f"🔍 Extraction JSON depuis: {raw_response[:200]}...")

    # ── Nettoyage initial ────────────────────────────────────────────────────
    cleaned = raw_response.strip()

    # Supprimer les marqueurs Markdown si présents
    cleaned = re.sub(r"```json\s*", "", cleaned)
    cleaned = re.sub(r"```\s*", "", cleaned)
    cleaned = cleaned.strip()

    # ── Niveau 1 : Parser direct ─────────────────────────────────────────────
    try:
        data = json.loads(cleaned)
        logger.info("✅ JSON extrait directement (niveau 1)")
        return _validate_and_build_result(data)
    except json.JSONDecodeError:
        logger.debug("Niveau 1 échoué, tentative niveau 2...")

    # ── Niveau 2 : Extraction par regex (premier JSON valide) ────────────────
    json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
    matches = re.findall(json_pattern, cleaned, re.DOTALL)

    for match in matches:
        try:
            data = json.loads(match)
            if "summary" in data:  # Vérification minimale
                logger.info("✅ JSON extrait par regex (niveau 2)")
                return _validate_and_build_result(data)
        except json.JSONDecodeError:
            continue

    # ── Niveau 3 : Extraction élargie ────────────────────────────────────────
    start_idx = cleaned.find('{')
    end_idx = cleaned.rfind('}')

    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        potential_json = cleaned[start_idx:end_idx + 1]
        try:
            data = json.loads(potential_json)
            logger.info("✅ JSON extrait par indices (niveau 3)")
            return _validate_and_build_result(data)
        except json.JSONDecodeError:
            logger.debug("Niveau 3 échoué, utilisation du fallback...")

    # ── Niveau 4 : Fallback intelligent ──────────────────────────────────────
    logger.warning("⚠️ Impossible d'extraire du JSON valide, utilisation du fallback")
    return _fallback_extraction(cleaned)


def _validate_and_build_result(data: Dict[str, Any]) -> AIAnalysisResult:
    """
    Valide et normalise les données JSON extraites.
    Filtre les systèmes pour ne garder que ceux reconnus.
    """
    # Extraction des systèmes détectés
    raw_systems = data.get("systems", [])

    # Filtrer et normaliser les systèmes (correspondance insensible à la casse)
    valid_systems = []
    for system in raw_systems:
        if isinstance(system, str):
            # Chercher une correspondance dans les systèmes connus
            matched = next(
                (s for s in settings.KNOWN_SYSTEMS if s.lower() == system.lower()),
                None
            )
            if matched:
                valid_systems.append(matched)
            else:
                logger.warning(f"⚠️ Système inconnu ignoré: '{system}'")

    # Dédupliquer
    valid_systems = list(dict.fromkeys(valid_systems))

    return AIAnalysisResult(
        summary=data.get("summary", "Analyse du ticket effectuée par l'IA."),
        systems=valid_systems,
        root_cause=data.get("root_cause"),
        suggested_priority=data.get("suggested_priority", "MEDIUM")
    )


def _fallback_extraction(text: str) -> AIAnalysisResult:
    """
    Extraction de secours par analyse textuelle simple.
    Détecte les systèmes en cherchant leurs noms dans le texte.
    """
    text_upper = text.upper()
    detected_systems = [
        system for system in settings.KNOWN_SYSTEMS
        if system.upper() in text_upper or system.replace(" ", "").upper() in text_upper
    ]

    # Extraire la première phrase comme résumé de secours
    summary_match = re.search(r'"summary"\s*:\s*"([^"]+)"', text)
    summary = summary_match.group(1) if summary_match else "Analyse effectuée - vérification manuelle recommandée."

    return AIAnalysisResult(
        summary=summary,
        systems=detected_systems,
        root_cause=None,
        suggested_priority="MEDIUM"
    )


# ══════════════════════════════════════════════════════════════════════════════
#  GÉNÉRATION DES TICKETS TECHNIQUES
# ══════════════════════════════════════════════════════════════════════════════

# Mapping système → équipe technique responsable
SYSTEM_TEAM_MAPPING = {
    "CRM":            "Équipe CRM & Relation Client",
    "SAP":            "Équipe ERP & SAP",
    "Billing":        "Équipe Facturation & Finance",
    "Authentication": "Équipe Sécurité & IAM",
    "Mobile App":     "Équipe Mobile (iOS/Android)",
    "Website":        "Équipe Web & Frontend",
    "Reporting":      "Équipe Data & Reporting",
}

# Templates de description technique par système
SYSTEM_DESCRIPTION_TEMPLATES = {
    "CRM": (
        "Analyser le dysfonctionnement signalé dans le système CRM en lien avec : {original_title}.\n\n"
        "Actions requises :\n"
        "• Vérifier les logs CRM pour identifier les erreurs\n"
        "• Contrôler les intégrations CRM avec les autres systèmes\n"
        "• Valider la cohérence des données clients\n"
        "• Tester les workflows CRM impactés\n\n"
        "Contexte : {summary}"
    ),
    "SAP": (
        "Investiguer l'anomalie SAP liée à : {original_title}.\n\n"
        "Actions requises :\n"
        "• Analyser les logs SAP (SM21, ST22) pour les erreurs\n"
        "• Vérifier les interfaces IDOC et RFC\n"
        "• Contrôler les flux de données entrants/sortants\n"
        "• Valider la configuration des modules SAP concernés\n\n"
        "Contexte : {summary}"
    ),
    "Billing": (
        "Traiter l'incident de facturation relatif à : {original_title}.\n\n"
        "Actions requises :\n"
        "• Analyser les transactions en échec dans le système de facturation\n"
        "• Vérifier les règles de calcul et les paramètres tarifaires\n"
        "• Contrôler les interfaces de paiement\n"
        "• Identifier et corriger les transactions bloquées\n\n"
        "Contexte : {summary}"
    ),
    "Authentication": (
        "Résoudre le problème d'authentification signalé : {original_title}.\n\n"
        "Actions requises :\n"
        "• Vérifier l'état des services d'authentification (SSO/LDAP/OAuth)\n"
        "• Contrôler les certificats SSL et leur validité\n"
        "• Analyser les logs d'accès pour les tentatives échouées\n"
        "• Valider la configuration des politiques de sécurité\n\n"
        "Contexte : {summary}"
    ),
    "Mobile App": (
        "Corriger le dysfonctionnement de l'application mobile : {original_title}.\n\n"
        "Actions requises :\n"
        "• Reproduire le bug sur les environnements iOS et Android\n"
        "• Analyser les crashlogs et les rapports d'erreur\n"
        "• Vérifier les appels API depuis l'application\n"
        "• Tester les versions impactées et déployer un correctif\n\n"
        "Contexte : {summary}"
    ),
    "Website": (
        "Corriger le problème identifié sur le site web : {original_title}.\n\n"
        "Actions requises :\n"
        "• Analyser les erreurs dans la console navigateur et les logs serveur\n"
        "• Vérifier la disponibilité et la performance du site\n"
        "• Tester les fonctionnalités impactées sur différents navigateurs\n"
        "• Déployer un correctif après validation en recette\n\n"
        "Contexte : {summary}"
    ),
    "Reporting": (
        "Résoudre l'anomalie dans le système de reporting : {original_title}.\n\n"
        "Actions requises :\n"
        "• Vérifier les jobs de génération de rapports (planificateur)\n"
        "• Analyser les sources de données et leur disponibilité\n"
        "• Contrôler les permissions d'accès aux données\n"
        "• Valider et relancer les rapports en erreur\n\n"
        "Contexte : {summary}"
    ),
}


def determine_priority(suggested: Optional[str], original_priority: Optional[str]) -> TicketPriority:
    """
    Détermine la priorité finale du ticket technique.
    Prend la priorité la plus élevée entre suggestion IA et priorité initiale.
    """
    priority_order = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}

    ai_level = priority_order.get(str(suggested).upper() if suggested else "", 2)
    orig_level = priority_order.get(str(original_priority).upper() if original_priority else "", 2)

    final_level = max(ai_level, orig_level)
    level_to_priority = {1: TicketPriority.LOW, 2: TicketPriority.MEDIUM, 3: TicketPriority.HIGH, 4: TicketPriority.CRITICAL}

    return level_to_priority[final_level]


def generate_technical_tickets(
    original_title: str,
    systems: List[str],
    summary: str,
    suggested_priority: Optional[str],
    original_priority: Optional[str]
) -> List[TechnicalTicket]:
    """
    Génère automatiquement un ticket technique par système détecté.

    Chaque ticket contient :
      - Un titre standardisé [SYSTÈME] Titre original
      - Une description technique structurée avec les actions requises
      - L'équipe responsable suggérée
      - La priorité calculée

    Args:
        original_title: Titre du ticket métier source
        systems: Liste des systèmes impactés détectés par l'IA
        summary: Résumé IA du problème
        suggested_priority: Priorité suggérée par l'IA
        original_priority: Priorité initiale du ticket source

    Returns:
        Liste de TechnicalTicket (un par système)
    """
    technical_tickets = []
    priority = determine_priority(suggested_priority, original_priority)

    for system in systems:
        # Titre formaté
        ticket_title = f"[{system.upper()}] {original_title}"

        # Description technique depuis le template
        template = SYSTEM_DESCRIPTION_TEMPLATES.get(
            system,
            "Analyser et corriger le problème signalé : {original_title}.\n\nContexte : {summary}"
        )
        ticket_description = template.format(
            original_title=original_title,
            summary=summary
        )

        # Équipe suggérée
        suggested_team = SYSTEM_TEAM_MAPPING.get(system, "Équipe IT Support")

        technical_ticket = TechnicalTicket(
            system=system,
            title=ticket_title,
            description=ticket_description,
            priority=priority,
            suggested_team=suggested_team
        )
        technical_tickets.append(technical_ticket)
        logger.info(f"🎫 Ticket technique généré → [{system}] Priorité: {priority.value}")

    return technical_tickets


# ══════════════════════════════════════════════════════════════════════════════
#  FONCTION PRINCIPALE — ANALYZE TICKET
# ══════════════════════════════════════════════════════════════════════════════

async def analyze_ticket(ticket: TicketRequest) -> AnalyzeResponse:
    """
    Fonction principale du service IA.
    Orchestre tout le pipeline d'analyse :

    1. Construction du prompt
    2. Appel Ollama/Llama3
    3. Extraction du JSON
    4. Génération des tickets techniques
    5. Assemblage de la réponse finale

    Args:
        ticket: TicketRequest validé par Pydantic

    Returns:
        AnalyzeResponse complet prêt pour Spring Boot

    Raises:
        ConnectionError, TimeoutError, RuntimeError, ValueError
    """
    start_time = time.time()

    logger.info(f"🚀 Début analyse | Ticket: '{ticket.title}' | ID: {ticket.ticket_id or 'N/A'}")

    # ── Étape 1 : Construire le prompt ───────────────────────────────────────
    prompt = build_analysis_prompt(ticket.title, ticket.description)
    logger.debug(f"📝 Prompt construit ({len(prompt)} caractères)")

    # ── Étape 2 : Appeler Ollama ─────────────────────────────────────────────
    raw_response = await call_ollama(prompt)

    # ── Étape 3 : Extraire et valider le JSON ────────────────────────────────
    analysis_result = extract_json_from_response(raw_response)

    logger.info(
        f"🧠 Analyse IA terminée | "
        f"Systèmes détectés: {analysis_result.systems} | "
        f"Priorité suggérée: {analysis_result.suggested_priority}"
    )

    # ── Étape 4 : Générer les tickets techniques ─────────────────────────────
    technical_tickets = generate_technical_tickets(
        original_title=ticket.title,
        systems=analysis_result.systems,
        summary=analysis_result.summary,
        suggested_priority=analysis_result.suggested_priority,
        original_priority=ticket.priority.value if ticket.priority else None
    )

    # ── Étape 5 : Calculer le temps de traitement ────────────────────────────
    processing_time = (time.time() - start_time) * 1000  # en ms

    logger.info(
        f"✅ Analyse complète | "
        f"{len(technical_tickets)} tickets générés | "
        f"Temps: {processing_time:.1f}ms"
    )

    # ── Étape 6 : Construire et retourner la réponse ─────────────────────────
    return AnalyzeResponse(
        success=True,
        ticket_id=ticket.ticket_id,
        summary=analysis_result.summary,
        systems_detected=analysis_result.systems,
        root_cause=analysis_result.root_cause,
        technical_tickets=technical_tickets,
        ai_model=settings.OLLAMA_MODEL,
        processing_time_ms=round(processing_time, 2)
    )


# ══════════════════════════════════════════════════════════════════════════════
#  HEALTH CHECK OLLAMA
# ══════════════════════════════════════════════════════════════════════════════

async def check_ollama_health() -> Dict[str, Any]:
    """
    Vérifie la disponibilité d'Ollama et du modèle configuré.
    Utilisé par l'endpoint /health.
    """
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            # Vérifier qu'Ollama répond
            response = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()

            data = response.json()
            models = [m.get("name", "") for m in data.get("models", [])]

            model_loaded = any(
                settings.OLLAMA_MODEL in m or settings.OLLAMA_MODEL.split(":")[0] in m
                for m in models
            )

            return {
                "ollama_connected": True,
                "model_loaded": model_loaded,
                "available_models": models
            }
    except Exception as e:
        logger.warning(f"⚠️ Health check Ollama échoué: {str(e)}")
        return {
            "ollama_connected": False,
            "model_loaded": False,
            "available_models": []
        }
