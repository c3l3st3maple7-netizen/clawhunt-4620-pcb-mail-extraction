"""Extract PCB production requirements from customer mail threads."""

from __future__ import annotations

from .extract import Requirement, extract
from .loader import Mail, load_mails

__version__ = "2.0.0"
__all__ = ["Mail", "Requirement", "__version__", "extract", "load_mails"]
