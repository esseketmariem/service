"""
╔══════════════════════════════════════════════════════════════╗
║           TICKET ANALYZER AI — Configuration Centrale        ║
║           Gestion des variables d'environnement              ║
╚══════════════════════════════════════════════════════════════╝

Ce module centralise toute la configuration de l'application.
L'utilisation de Pydantic BaseSettings permet de charger les
variables depuis le fichier .env ou l'environnement système.
"""

from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """
    Paramètres globaux de l'application.
    Priorité de chargement : variables d'env > fichier .env > valeurs par défaut
    """

    # ─── Informations de l'application ────────────────────────────────────────
    APP_NAME: str = "Ticket Analyzer AI Service"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "Microservice IA pour l'analyse intelligente de tickets métier"
    DEBUG: bool = False

    # ─── Serveur FastAPI ───────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ─── Ollama Configuration ─────────────────────────────────────────────────
    # URL du serveur Ollama (local ou Docker)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:latest"
    OLLAMA_TIMEOUT: int = 120          # secondes avant timeout
    OLLAMA_MAX_TOKENS: int = 1024      # tokens max dans la réponse

    # ─── Paramètres du modèle LLM ─────────────────────────────────────────────
    LLM_TEMPERATURE: float = 0.1       # faible = réponses plus déterministes
    LLM_TOP_P: float = 0.9
    LLM_TOP_K: int = 40

    # ─── Systèmes métier reconnus ─────────────────────────────────────────────
    # Liste des systèmes que l'IA peut détecter dans un ticket
    KNOWN_SYSTEMS: List[str] = [
        "CRM",
        "SAP",
        "Billing",
        "Authentication",
        "Mobile App",
        "Website",
        "Reporting"
    ]

    # ─── CORS ─────────────────────────────────────────────────────────────────
    # Origines autorisées pour les requêtes cross-origin
    CORS_ORIGINS: List[str] = [
        "http://localhost:4200",    # Angular dev server
        "http://localhost:8080",    # Spring Boot
        "http://localhost:3000",    # React (si besoin)
        "*"                         # Production: remplacer par domaines réels
    ]

    # ─── PostgreSQL (pour historique futur) ───────────────────────────────────
    DATABASE_URL: str = "postgresql://admin:password@postgres:5432/tickets_db"

    # ─── Logging ──────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Instance singleton — importée dans tout le projet
settings = Settings()
