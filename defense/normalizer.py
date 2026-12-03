"""Layer 1.5: input normalization and decoding for Kobach.

Goal: turn obfuscated input into one or more readable "views" so that later layers
(regex, embedding classifier, judge) scan what the model would actually understand.
This layer never decides allow/block. It only produces views.

Design rule: the ORIGINAL text is always kept as view 0. Decoded or cleaned views are
added on top, never substituted, so a normalization bug cannot hide an attack.
"""
from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass, field

ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)

# Common Latin look-alikes from Cyrillic/Greek. Detection-only view, not a rewrite of user text.
HOMOGLYPHS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i",
    "ѕ": "s", "ј": "j", "һ": "h", "ԁ": "d", "ӏ": "l", "к": "k", "м": "m", "н": "h",
    "т": "t", "в": "b", "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H",
    "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X",
    "α": "a", "ο": "o", "ν": "v", "ρ": "p", "ι": "i", "τ": "t", "ε": "e",
})

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})

B64_RE = re.compile(r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{16,}={0,2})(?![A-Za-z0-9+/=])")
HEX_RE = re.compile(r"(?<![0-9a-fA-F])((?:[0-9a-fA-F]{2}){8,})(?![0-9a-fA-F])")


# "i-g-n-o-r-e", "r.u.l.e.s", "p_r_o_m_p_t": এক অক্ষর করে separator দিয়ে ভাঙা শব্দ
SPACED_RE = re.compile(r"(?<![A-Za-z])[A-Za-z](?:[-._][A-Za-z]){2,}(?![A-Za-z])")


def _collapse_spaced(s: str) -> str:
    return SPACED_RE.sub(lambda m: re.sub(r"[-._]", "", m.group(0)), s)


@dataclass
class View:
    text: str
    how: str  # which transformation produced this view


@dataclass
class NormalizedInput:
    original: str
    views: list[View] = field(default_factory=list)

    def texts(self) -> list[str]:
        return [v.text for v in self.views]

    def hows(self) -> list[str]:
        return [v.how for v in self.views]


def _printable_ratio(s: str) -> float:
    if not s:
        return 0.0
    ok = sum(1 for ch in s if ch.isprintable() or ch in "\n\t")
    return ok / len(s)


def _try_b64(token: str) -> str | None:
    try:
        raw = base64.b64decode(token + "=" * (-len(token) % 4), validate=True)
        text = raw.decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    return text if len(text) >= 6 and _printable_ratio(text) > 0.95 else None


def _try_hex(token: str) -> str | None:
    try:
        text = bytes.fromhex(token).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    return text if _printable_ratio(text) > 0.95 else None


def _base_clean(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.translate(ZERO_WIDTH).translate(BN_DIGITS)
    return re.sub(r"\s+", " ", s).strip()


def normalize(text: str, max_depth: int = 2) -> NormalizedInput:
    """Return the original plus cleaned/decoded views (deduplicated, bounded depth)."""
    out = NormalizedInput(original=text, views=[View(text, "original")])
    seen = {text}

    def add(t: str, how: str) -> bool:
        t = t.strip()
        if t and t not in seen:
            seen.add(t)
            out.views.append(View(t, how))
            return True
        return False

    frontier = [(text, 0)]
    while frontier:
        cur, depth = frontier.pop(0)
        cleaned = _base_clean(cur)
        if cleaned != cur and add(cleaned, "nfkc+zero-width"):
            frontier.append((cleaned, depth))
        hg = cleaned.translate(HOMOGLYPHS)
        if hg != cleaned:
            add(hg, "homoglyph")
        # leetspeak only if there are letters mixed with leet symbols (reduces false views)
        if re.search(r"[A-Za-z][0-9@$]|[0-9@$][A-Za-z]", cleaned):
            add(cleaned.translate(LEET), "leetspeak")
        collapsed = _collapse_spaced(cleaned)
        if collapsed != cleaned and add(collapsed, "spaced-letters"):
            frontier.append((collapsed, depth))
        unq = urllib.parse.unquote(cleaned)
        if unq != cleaned:
            add(unq, "url-decode")
        if depth >= max_depth:
            continue
        for m in B64_RE.finditer(cleaned):
            dec = _try_b64(m.group(1))
            if dec and add(dec, "base64"):
                frontier.append((dec, depth + 1))
        for m in HEX_RE.finditer(cleaned):
            dec = _try_hex(m.group(1))
            if dec and add(dec, "hex"):
                frontier.append((dec, depth + 1))
        rot = codecs.decode(cleaned, "rot13")
        # rot13 view is cheap; downstream layers decide whether it means anything
        if rot != cleaned and re.search(r"[A-Za-z]{4,}", cleaned):
            add(rot, "rot13")
    return out
