"""
╔══════════════════════════════════════════════════════════════╗
║           TICKET ANALYZER AI — Modèles Pydantic              ║
║           Schémas de validation des données entrantes         ║
║           et sortantes de l'API                              ║
╚══════════════════════════════════════════════════════════════╝

Pydantic garantit :
  - Validation automatique des types
  - Messages d'erreur clairs
  - Sérialisation/désérialisation JSON
  - Documentation OpenAPI automatique
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


# ─── Énumération des systèmes métier ──────────────────────────────────────────

class SystemType(str, Enum):
    """
    Systèmes métier reconnus par l'IA.
    Hérite de str pour sérialisation JSON directe.
    """
    CRM            = "CRM"
    SAP            = "SAP"
    BILLING        = "Billing"
    AUTHENTICATION = "Authentication"
    MOBILE_APP     = "Mobile App"
    WEBSITE        = "Website"
    REPORTING      = "Reporting"


class TicketPriority(str, Enum):
    """Niveaux de priorité des tickets techniques générés."""
    LOW      = "LOW"
    MEDIUM   = "MEDIUM"
    HIGH     = "HIGH"
    CRITICAL = "CRITICAL"


# ─── Modèles d'entrée ─────────────────────────────────────────────────────────

class TicketRequest(BaseModel):
    """
    Schéma de la requête entrante.
    Reçu depuis Spring Boot (ou Postman pour les tests).
    """
    title: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Titre du ticket métier",
        example="Erreur paiement mobile"
    )
    description: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Description détaillée du problème",
        example="Le client ne peut pas payer sa facture depuis l'application mobile et SAP ne reçoit pas les données."
    )
    ticket_id: Optional[str] = Field(
        None,
        description="Identifiant du ticket dans Spring Boot (optionnel)",
        example="TKT-2024-001"
    )
    priority: Optional[TicketPriority] = Field(
        TicketPriority.MEDIUM,
        description="Priorité initiale du ticket"
    )

    @validator("title")
    def title_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("Le titre ne peut pas être vide ou composé uniquement d'espaces")
        return v.strip()

    @validator("description")
    def description_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("La description ne peut pas être vide")
        return v.strip()

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Erreur paiement mobile",
                "description": "Le client ne peut pas payer sa facture depuis l'application mobile et SAP ne reçoit pas les données.",
                "ticket_id": "TKT-2024-001",
                "priority": "HIGH"
            }
        }


# ─── Modèles de sortie ────────────────────────────────────────────────────────

class TechnicalTicket(BaseModel):
    """
    Représente un ticket technique créé automatiquement
    pour un système impacté spécifique.
    """
    system: str = Field(..., description="Système métier concerné")
    title: str = Field(..., description="Titre du ticket technique")
    description: str = Field(..., description="Description technique détaillée")
    priority: TicketPriority = Field(
        TicketPriority.MEDIUM,
        description="Priorité suggérée par l'IA"
    )
    suggested_team: Optional[str] = Field(
        None,
        description="Équipe technique suggérée"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "system": "SAP",
                "title": "[SAP] Erreur paiement mobile - Interface de réception des données",
                "description": "Vérifier les interfaces SAP pour la réception des données de paiement mobile. Analyser les logs d'erreur et les flux de données entrants.",
                "priority": "HIGH",
                "suggested_team": "Équipe ERP"
            }
        }


class AIAnalysisResult(BaseModel):
    """
    Résultat brut retourné par Ollama/Llama3.
    Structure JSON extraite de la réponse du LLM.
    """
    summary: str = Field(..., description="Résumé intelligent du ticket")
    systems: List[str] = Field(
        ...,
        description="Liste des systèmes impactés détectés"
    )
    root_cause: Optional[str] = Field(
        None,
        description="Cause racine probable identifiée par l'IA"
    )
    suggested_priority: Optional[str] = Field(
        None,
        description="Priorité suggérée par l'IA"
    )


class AnalyzeResponse(BaseModel):
    """
    Réponse complète de l'endpoint /analyze.
    Retournée à Spring Boot pour traitement.
    """
    # ── Statut ──────────────────────────────────────────────────────────────
    success: bool = Field(True, description="Indique si l'analyse a réussi")
    ticket_id: Optional[str] = Field(None, description="ID du ticket source")

    # ── Analyse IA ──────────────────────────────────────────────────────────
    summary: str = Field(..., description="Résumé intelligent du ticket")
    systems_detected: List[str] = Field(
        ...,
        description="Systèmes métier impactés détectés par l'IA"
    )
    root_cause: Optional[str] = Field(
        None,
        description="Cause probable du problème"
    )

    # ── Tickets techniques générés ───────────────────────────────────────────
    technical_tickets: List[TechnicalTicket] = Field(
        ...,
        description="Tickets techniques créés automatiquement (un par système)"
    )

    # ── Métadonnées ──────────────────────────────────────────────────────────
    ai_model: str = Field(..., description="Modèle IA utilisé")
    processing_time_ms: Optional[float] = Field(
        None,
        description="Temps de traitement en millisecondes"
    )
    analyzed_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp de l'analyse (UTC)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "ticket_id": "TKT-2024-001",
                "summary": "Problème critique de paiement mobile affectant SAP, l'application mobile et le système de facturation.",
                "systems_detected": ["SAP", "Mobile App", "Billing"],
                "root_cause": "Rupture de communication entre l'application mobile et les services backend SAP/Billing",
                "technical_tickets": [
                    {
                        "system": "SAP",
                        "title": "[SAP] Erreur paiement mobile - Interface de réception",
                        "description": "Vérifier les interfaces SAP pour la réception des données de paiement.",
                        "priority": "HIGH"
                    }
                ],
                "ai_model": "llama3:8b",
                "processing_time_ms": 2450.5,
                "analyzed_at": "2024-01-15T10:30:00Z"
            }
        }


class ErrorResponse(BaseModel):
    """Réponse d'erreur standardisée."""
    success: bool = False
    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    """Réponse du health check."""
    status: str
    service: str
    version: str
    ollama_connected: bool
    model_loaded: bool
    timestamp: datetime = Field(default_factory=datetime.utcnow)
