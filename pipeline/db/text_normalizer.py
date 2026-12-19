import re
import unicodedata

_TRADEMARK_RE = re.compile(r"[™®©]|\((?:TM|R)\)", re.IGNORECASE)
_MULTI_ENTITY_SPLIT_RE = re.compile(r"\s*/\s*")
_TRAILING_CHECKLIST_RE = re.compile(r"\s+checklist\s*$", re.IGNORECASE)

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
