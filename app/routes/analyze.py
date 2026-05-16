"""
╔══════════════════════════════════════════════════════════════╗
║           TICKET ANALYZER AI — Routes FastAPI                ║
║           Endpoints REST de l'API                            ║
╚══════════════════════════════════════════════════════════════╝

Routes disponibles :
  POST /analyze        → Analyse un ticket métier avec l'IA
  GET  /health         → Vérifie la santé du service
  GET  /systems        → Liste les systèmes reconnus
"""

import logging
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from app.models.ticket import (
    TicketRequest,
    AnalyzeResponse,
    ErrorResponse,
    HealthResponse
)
from app.services.ai_service import analyze_ticket, check_ollama_health
from app.core.config import settings

# ─── Logger ───────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

# ─── Router ───────────────────────────────────────────────────────────────────
router = APIRouter()


# ══════════════════════════════════════════════════════════════════════════════
#  POST /analyze — Endpoint principal
# ══════════════════════════════════════════════════════════════════════════════

@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyser un ticket métier avec l'IA",
    description="""
    **Endpoint principal du microservice IA.**

    Reçoit un ticket métier (titre + description), l'analyse avec Llama3 via Ollama,
    et retourne :
    - Un résumé intelligent
    - Les systèmes impactés détectés
    - Des tickets techniques prêts à créer dans Spring Boot

    **Systèmes reconnus :** CRM, SAP, Billing, Authentication, Mobile App, Website, Reporting
    """,
    responses={
        200: {"description": "Analyse réussie", "model": AnalyzeResponse},
        400: {"description": "Données invalides"},
        503: {"description": "Service IA indisponible (Ollama non démarré)"},
        500: {"description": "Erreur interne du serveur"},
    },
    tags=["Analyse IA"]
)
async def analyze_ticket_endpoint(
    ticket: TicketRequest,
    request: Request
) -> AnalyzeResponse:
    """
    **Analyse un ticket métier avec Llama3.**

    ### Flux de traitement :
    1. Validation Pydantic de la requête
    2. Construction du prompt engineeré
    3. Appel Ollama (llama3:8b)
    4. Extraction JSON de la réponse
    5. Génération des tickets techniques
    6. Retour JSON exploitable par Spring Boot
    """
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"📨 Requête POST /analyze | IP: {client_ip} | Titre: '{ticket.title}'")

    try:
        result = await analyze_ticket(ticket)
        logger.info(
            f"✅ Réponse envoyée | "
            f"{len(result.systems_detected)} systèmes | "
            f"{len(result.technical_tickets)} tickets générés"
        )
        return result

    except ConnectionError as e:
        # Ollama n'est pas lancé
        logger.error(f"❌ Connexion Ollama impossible: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "Service IA indisponible",
                "message": str(e),
                "solution": "Lancez Ollama avec : ollama serve"
            }
        )

    except TimeoutError as e:
        # Timeout Ollama
        logger.error(f"⏱️ Timeout Ollama: {str(e)}")
        raise HTTPException(
            status_code=504,
            detail={
                "error": "Timeout du service IA",
                "message": str(e),
                "solution": "Augmentez OLLAMA_TIMEOUT ou attendez que le modèle se charge"
            }
        )

    except ValueError as e:
        # Données invalides ou extraction JSON échouée
        logger.error(f"❌ Erreur de valeur: {str(e)}")
        raise HTTPException(
            status_code=422,
            detail={
                "error": "Erreur de traitement IA",
                "message": str(e)
            }
        )

    except Exception as e:
        # Erreur inattendue
        logger.exception(f"💥 Erreur inattendue dans /analyze: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Erreur interne du serveur",
                "message": "Une erreur inattendue s'est produite lors de l'analyse"
            }
        )


# ══════════════════════════════════════════════════════════════════════════════
#  GET /health — Health Check
# ══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Vérifier l'état du service",
    description="Vérifie que FastAPI est opérationnel et qu'Ollama est accessible.",
    tags=["Monitoring"]
)
async def health_check() -> HealthResponse:
    """
    **Health check du microservice IA.**
    Vérifie :
    - Que FastAPI fonctionne
    - Qu'Ollama est accessible
    - Que le modèle Llama3 est chargé
    """
    logger.debug("GET /health")
    ollama_status = await check_ollama_health()

    status = "healthy" if ollama_status["ollama_connected"] else "degraded"

    return HealthResponse(
        status=status,
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        ollama_connected=ollama_status["ollama_connected"],
        model_loaded=ollama_status["model_loaded"]
    )


# ══════════════════════════════════════════════════════════════════════════════
#  GET /systems — Liste des systèmes
# ══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/systems",
    summary="Lister les systèmes reconnus",
    description="Retourne la liste des systèmes métier que l'IA peut détecter.",
    tags=["Configuration"]
)
async def list_systems():
    """**Liste les systèmes métier reconnus par l'IA.**"""
    return {
        "systems": settings.KNOWN_SYSTEMS,
        "count": len(settings.KNOWN_SYSTEMS),
        "model": settings.OLLAMA_MODEL
    }
