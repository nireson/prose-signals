"""One module per signal. Each exposes a ``compute(...) -> SignalResult`` function."""

from . import burstiness, openers, passive, perplexity, transitions

__all__ = ["burstiness", "openers", "passive", "perplexity", "transitions"]
