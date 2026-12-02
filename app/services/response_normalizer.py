"""
LLM Response Normalisation

A small language model asked for strict JSON will produce structurally valid
but semantically empty output surprisingly often. Observed shapes from
Llama 3.2 on this prompt include:

    "root_cause": []                       empty list
    "root_cause": [[]]                     list containing an empty list
    "root_cause": [""]                     list containing an empty string
    "root_cause": "[]"                     the literal string "[]"
    "root_cause": ["N/A"]                  placeholder text
    "root_cause": [["a", "b"], "c"]        nested lists
    "root_cause": [{"cause": "RFC down"}]  list of objects
    "root_cause": "RFC down, queue blocked"  comma-joined string
    "root_cause": None

The previous pipeline applied its "fall back to the retrieved record" check
BEFORE coercing these to strings, so `[[]]` counted as present (it is a
non-empty list), the fallback never fired, and `str([])` was rendered in the
dashboard as the literal text "[]".

This module normalises first and falls back second. clean_list() reduces any
of the shapes above to a list of meaningful strings, returning [] when nothing
survives — which then correctly triggers the knowledge-base fallback.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, List

# Values a model emits to mean "nothing here". Compared case-insensitively
# after stripping surrounding punctuation and whitespace.
PLACEHOLDERS = {
    "",
    "-",
    "--",
    "n/a",
    "na",
    "none",
    "null",
    "nil",
    "nan",
    "[]",
    "{}",
    "''",
    '""',
    "not applicable",
    "not available",
    "no data",
    "no information",
    "no information available",
    "unknown",
    "undefined",
    "todo",
    "tbd",
    "string",
    "insufficient evidence",
    "no evidence",
    "no root cause identified",
    "no diagnostic steps",
    "no resolution",
}

# Keys worth reading when a model returns a list of objects instead of strings.
TEXT_KEYS = (
    "text",
    "value",
    "description",
    "detail",
    "details",
    "step",
    "action",
    "cause",
    "root_cause",
    "reason",
    "resolution",
    "recommendation",
    "summary",
    "name",
    "title",
)

# Leading list markers a model adds even when told to return an array:
# "1. ", "2) ", "- ", "* ", "• ", "Step 3: "
_LEADING_MARKER = re.compile(
    r"^\s*(?:[-*•–—]\s*|\(?\d{1,2}[.)]\s*|step\s*\d{1,2}\s*[:.)-]\s*)",
    re.IGNORECASE,
)

_WHITESPACE = re.compile(r"\s+")

# Minimum length for a value to count as content. Deliberately low: SAP uses
# genuinely short values such as escalation level "L1", priority "P2" and
# transaction codes. A value must also contain at least one alphanumeric
# character, which is what actually filters out stray punctuation.
MIN_MEANINGFUL_LENGTH = 2


# ---------------------------------------------------------------------------
# scalars
# ---------------------------------------------------------------------------


def _is_placeholder(text: str) -> bool:
    stripped = text.strip().strip("\"'`").strip().rstrip(".").strip()
    return stripped.lower() in PLACEHOLDERS


def clean_text(value: Any, fallback: str = "") -> str:
    """Reduce any scalar to clean display text, or `fallback` if meaningless."""
    if value is None or isinstance(value, (list, tuple, set, dict)):
        return fallback

    if isinstance(value, bool):
        return "Yes" if value else "No"

    text = str(value)
    text = _WHITESPACE.sub(" ", text).strip()
    text = _LEADING_MARKER.sub("", text).strip()

    if not text or _is_placeholder(text):
        return fallback

    # a bare number is legitimate content (priority 4, SLA 8, level 2)
    if text.isdigit():
        return text

    if len(text) < MIN_MEANINGFUL_LENGTH:
        return fallback

    if not any(character.isalnum() for character in text):
        return fallback

    return text


# ---------------------------------------------------------------------------
# lists
# ---------------------------------------------------------------------------


def _flatten(value: Any, depth: int = 0) -> Iterable[Any]:
    """Yield scalars from arbitrarily nested lists / tuples / dicts."""
    if depth > 6:  # pathological nesting guard
        return

    if value is None:
        return

    if isinstance(value, dict):
        for key in TEXT_KEYS:
            if key in value:
                yield from _flatten(value[key], depth + 1)
                return
        # no recognised key: fall back to the values themselves
        for item in value.values():
            yield from _flatten(item, depth + 1)
        return

    if isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _flatten(item, depth + 1)
        return

    yield value


def _split_if_joined(text: str) -> List[str]:
    """Split a single string that is really several items.

    Only splits on newlines, semicolons, or numbered markers — never on bare
    commas, because SAP sentences legitimately contain them
    ("Check SM59, then review SLG1" is one step, not two).
    """
    if "\n" in text:
        parts = text.split("\n")
    elif ";" in text and text.count(";") >= 1:
        parts = text.split(";")
    else:
        # "1. Check SM59\n2. Review SLG1" -> split before each marker.
        #
        # The marker must start the string or follow a newline. Matching a
        # number after any whitespace corrupted real content: "Raise the
        # timeout to 60. Retest replication" split into two items AND lost
        # the "60", because the leading-marker regex then ate it.
        marked = re.split(r"(?=(?:^|\n)\s*\d{1,2}[.)]\s)", text)
        parts = marked if len(marked) > 1 else [text]

    return [part for part in (p.strip() for p in parts) if part]


def clean_list(value: Any, max_items: int = 12) -> List[str]:
    """Reduce any of the malformed shapes in the module docstring to a
    list of meaningful strings. Returns [] when nothing survives."""

    if value is None:
        return []

    # a bare string may hold several items
    if isinstance(value, str):
        candidates = _split_if_joined(value)
    else:
        candidates = []
        for item in _flatten(value):
            if isinstance(item, str):
                candidates.extend(_split_if_joined(item))
            else:
                candidates.append(item)

    cleaned: List[str] = []
    seen: set[str] = set()

    for candidate in candidates:
        text = clean_text(candidate)
        if not text:
            continue

        key = text.lower().rstrip(".")
        if key in seen:  # models repeat themselves
            continue

        seen.add(key)
        cleaned.append(text)

        if len(cleaned) >= max_items:
            break

    return cleaned


# ---------------------------------------------------------------------------
# whole-recommendation normalisation
# ---------------------------------------------------------------------------

LIST_FIELDS = ("root_cause", "diagnostic_steps", "recommended_resolution")

TEXT_FIELDS = (
    "issue_summary",
    "responsible_department",
    "resolver_role",
    "support_team",
    "business_impact",
    "confidence_level",
)


def normalize_recommendation(recommendation: Any) -> dict:
    """Coerce a raw parsed LLM response into a clean dictionary.

    Runs BEFORE the knowledge-base fallback, so that a field which normalises
    to nothing is correctly treated as absent.
    """
    if not isinstance(recommendation, dict):
        return {}

    normalised: dict = dict(recommendation)

    for field in LIST_FIELDS:
        normalised[field] = clean_list(normalised.get(field))

    for field in TEXT_FIELDS:
        if field in normalised:
            normalised[field] = clean_text(normalised.get(field))

    return normalised


# ---------------------------------------------------------------------------
# citation validation
# ---------------------------------------------------------------------------

_CITATION = re.compile(r"\(\s*EVIDENCE\s*(\d{1,2})\s*\)", re.IGNORECASE)


def validate_citations(items: List[str], record_count: int) -> tuple[List[str], int]:
    """Check every "(EVIDENCE n)" marker against the records actually retrieved.

    The prompt asks the model to cite which retrieved incident supports each
    statement. Nothing stops it citing EVIDENCE 7 when only three records were
    retrieved — an unverifiable citation, which matters for a system whose
    whole claim is that recommendations are traceable to a source.

    An out-of-range marker is stripped: the statement text is kept, because it
    may still be sound, but the unsupported provenance claim is removed rather
    than shown to a reader who cannot check it.

    Returns (validated_items, number_of_invalid_citations).
    """
    validated: List[str] = []
    invalid = 0

    for item in items:
        def replace(match: "re.Match[str]") -> str:
            nonlocal invalid
            index = int(match.group(1))
            if 1 <= index <= record_count:
                return f"(EVIDENCE {index})"
            invalid += 1
            return ""

        cleaned = _CITATION.sub(replace, item)
        cleaned = _WHITESPACE.sub(" ", cleaned).strip()

        if cleaned:
            validated.append(cleaned)

    return validated, invalid


def strip_citations(text: str) -> str:
    """Remove every evidence marker — for plain-text contexts."""
    return _WHITESPACE.sub(" ", _CITATION.sub("", text)).strip()


def split_citation(text: str) -> tuple[str, int | None]:
    """Split a trailing marker off a statement -> (statement, index or None)."""
    matches = list(_CITATION.finditer(text))
    if not matches:
        return text.strip(), None
    last = matches[-1]
    statement = (text[: last.start()] + text[last.end():]).strip()
    return _WHITESPACE.sub(" ", statement), int(last.group(1))
