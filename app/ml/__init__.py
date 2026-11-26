"""
Stage 1 Lead Conversion Intelligence System (Offline ML Package).

Isolated from runtime FastAPI endpoints, LangChain agent tools, and database models.
"""

from app.ml.config import MLConfig, ml_config

__all__ = ["MLConfig", "ml_config"]
