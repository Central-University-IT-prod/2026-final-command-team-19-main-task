# Compatibility shim — RatingConfig lives in app.models.admin
from app.models.admin import RatingConfig  # noqa: F401

__all__ = ["RatingConfig"]
