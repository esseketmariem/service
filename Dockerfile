# ╔══════════════════════════════════════════════════════════════╗
# ║           TICKET ANALYZER AI — Dockerfile                    ║
# ║           Image Docker du microservice Python/FastAPI        ║
# ╚══════════════════════════════════════════════════════════════╝

# ─── Étape 1 : Image de base légère Python ────────────────────────────────────
FROM python:3.11-slim

# Métadonnées de l'image
LABEL maintainer="PFE Ticket Analyzer Team"
LABEL description="Microservice IA FastAPI + Ollama pour l'analyse de tickets"
LABEL version="1.0.0"

# ─── Variables d'environnement Python ────────────────────────────────────────
# PYTHONDONTWRITEBYTECODE : évite les fichiers .pyc inutiles
# PYTHONUNBUFFERED : logs en temps réel dans Docker (pas de buffering)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# ─── Répertoire de travail ────────────────────────────────────────────────────
WORKDIR /app

# ─── Dépendances système minimales ───────────────────────────────────────────
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ─── Installation des dépendances Python ─────────────────────────────────────
# Copier requirements en premier (optimisation cache Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ─── Copie du code source ─────────────────────────────────────────────────────
COPY app/ ./app/
COPY .env.example .env

# ─── Port exposé ─────────────────────────────────────────────────────────────
EXPOSE 8000

# ─── Health check Docker ─────────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# ─── Commande de démarrage ───────────────────────────────────────────────────
# Workers=1 pour dev, augmenter en production selon les besoins
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--log-level", "info"]
