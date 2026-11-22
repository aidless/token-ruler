"""Token estimators with one interface: estimate_tokens(text, method) -> (tokens, method).

The returned method is the one actually used: tiktoken falls back to char4
when it is not installed, so a fallback is never reported as a tokenizer count.
"""
from __future__ import annotations

import math

CHAR4 = "char4"
WORD = "word"
TIKTOKEN = "tiktoken"
METHODS = (CHAR4, WORD, TIKTOKEN)


def _char4(text: str) -> int:
    """chars/4 per file, rounded up (same 4-chars-per-token premise as compaction-probe)."""
    return math.ceil(len(text) / 4)


def estimate_tokens(text: str, method: str = CHAR4) -> tuple[int, str]:
    """Return (estimated tokens, effective method) for one text.

    char4: ceil(len(text) / 4); word: len(text.split());
    tiktoken: cl100k_base when the optional package is importable, else char4.
    """
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose from {', '.join(METHODS)}")
    if method == WORD:
        return len(text.split()), WORD
    if method == TIKTOKEN:
        try:
            import tiktoken
        except ImportError:
            return _char4(text), CHAR4
        return len(tiktoken.get_encoding("cl100k_base").encode(text)), TIKTOKEN
    return _char4(text), CHAR4
