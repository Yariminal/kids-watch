"""Very forgiving spoken-text scoring for kids and accents."""

import re
import unicodedata

_PUNCT = re.compile(r"[^\w\s']+", re.UNICODE)
_SPACE = re.compile(r"\s+")
# Tiny words kids often skip, or that dictation drops.
_SKIP = frozenset({"a", "an", "the", "and", "to", "of", "in", "on", "is", "it", "i"})


def normalize(text: str) -> str:
    raw = unicodedata.normalize("NFKD", str(text or ""))
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    raw = raw.lower().replace("’", "'").replace("‘", "'")
    raw = _PUNCT.sub(" ", raw)
    return _SPACE.sub(" ", raw).strip()


def tokens(text: str) -> list[str]:
    return [t for t in normalize(text).split(" ") if t]


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in _SKIP and len(t) > 1]


def _ratio(a: str, b: str) -> float:
    """Simple similarity without pulling in difflib for tiny strings only when needed."""
    import difflib
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def reading_score(expected: str, heard: str) -> dict:
    """Return {ok, score, matched, total, message} with a soft pass bar."""
    want = content_tokens(expected)
    got = content_tokens(heard)
    if not want:
        return {"ok": True, "score": 1.0, "matched": 0, "total": 0, "message": "All done"}
    if not got:
        return {
            "ok": False,
            "score": 0.0,
            "matched": 0,
            "total": len(want),
            "message": "I did not catch that — try again a little louder",
        }

    matched = 0
    used = [False] * len(got)
    for word in want:
        best_i = -1
        best = 0.0
        for i, other in enumerate(got):
            if used[i]:
                continue
            # Exact, prefix, or close edit for short kid words / accents.
            if word == other or word.startswith(other) or other.startswith(word):
                score = 1.0
            else:
                score = _ratio(word, other)
            if score >= 0.72 and score > best:
                best = score
                best_i = i
        if best_i >= 0:
            used[best_i] = True
            matched += 1

    total = len(want)
    coverage = matched / total
    whole = _ratio(normalize(expected), normalize(heard))
    # Soft bar: mostly the content words, or a decent whole-string match.
    ok = coverage >= 0.55 or whole >= 0.5 or (matched >= 3 and coverage >= 0.4)
    if ok:
        message = "Great reading!"
    elif coverage >= 0.3:
        message = "Almost — read it once more"
    else:
        message = "Let's try reading it again"
    return {
        "ok": ok,
        "score": round(max(coverage, whole), 3),
        "matched": matched,
        "total": total,
        "message": message,
    }
