import re
import unicodedata

_TRADEMARK_RE = re.compile(r"[™®©]|\((?:TM|R)\)", re.IGNORECASE)
_MULTI_ENTITY_SPLIT_RE = re.compile(r"\s*/\s*")
_TRAILING_CHECKLIST_RE = re.compile(r"\s+checklist\s*$", re.IGNORECASE)
_WORD_SPLIT_RE = re.compile(r"(\s+|[-/])")

_PRESERVE_UPPER = {
    "A&G", "AKA", "DNA", "FOTL", "GPK", "HTA", "II", "III", "IV",
    "MLB", "N43", "NBA", "NCAA", "NFL", "NHL", "NPB", "RC", "RPS",
    "SP", "SSP", "USA", "WBC",
}
_MINOR_WORDS = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to"}


def clean_display_name(value: str) -> str:
    """Strip trademark symbols (™, ®, ©) and collapse whitespace."""
    return re.sub(r"\s+", " ", _TRADEMARK_RE.sub("", value)).strip()


def normalize_entity_name(value: str) -> str:
    """Strip trademarks, accent-fold, and lowercase an entity name for deduplication."""
    cleaned = clean_display_name(value)
    nfkd = unicodedata.normalize("NFKD", cleaned)
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_str).strip().lower()


def split_entity_names(raw_value: str) -> list[str]:
    """Split multi-entity strings like 'Paul Skenes / Dylan Crews' into clean individual names."""
    return [
        clean_display_name(p)
        for p in _MULTI_ENTITY_SPLIT_RE.split(raw_value)
        if clean_display_name(p)
    ]


def strip_checklist_suffix(subset_name: str | None) -> str | None:
    if not subset_name:
        return None
    return _TRAILING_CHECKLIST_RE.sub("", subset_name.strip()).strip() or None


def to_display_title_case(value: str | None) -> str | None:
    """Convert shouting/mixed strings to Title Case while preserving card acronyms."""
    if value is None:
        return None
    collapsed = clean_display_name(value)
    if not collapsed:
        return None

    parts = _WORD_SPLIT_RE.split(collapsed)
    out: list[str] = []
    word_index = 0
    for token in parts:
        if not token or _WORD_SPLIT_RE.fullmatch(token):
            out.append(token)
            continue
        upper = token.upper()
        if upper in _PRESERVE_UPPER:
            out.append(upper)
        elif word_index > 0 and token.lower() in _MINOR_WORDS:
            out.append(token.lower())
        elif "'" in token or "’" in token:
            sep = "'" if "'" in token else "’"
            head, _, tail = token.partition(sep)
            out.append(f"{head[:1].upper()}{head[1:].lower()}{sep}{tail.lower()}")
        else:
            out.append(f"{token[:1].upper()}{token[1:].lower()}")
        word_index += 1
    return "".join(out)
