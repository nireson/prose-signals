"""prose-signals: measure the stylistic signals AI-text detectors use, without rewriting."""

from .analyzer import analyze
from .models import Report, Segment, SignalResult, Span
from .samples import list_samples, load_sample
from .signals.perplexity import PerplexityUnavailableError

__all__ = [
    "PerplexityUnavailableError",
    "Report",
    "Segment",
    "SignalResult",
    "Span",
    "analyze",
    "list_samples",
    "load_sample",
]
__version__ = "0.1.0"
