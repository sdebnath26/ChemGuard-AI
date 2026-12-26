"""ChemGuard-AI: deterministic checks, not certification of chemistry."""
from .harness import audit, review_candidates
__version__ = "0.5.0"
from .coordinator import feedback_review
__all__ = ["audit", "review_candidates", "feedback_review"]
