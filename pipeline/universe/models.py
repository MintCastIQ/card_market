from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


# ---------- Immutable release-level metadata ----------

@dataclass(frozen=True)
class Metadata:
    card_type: str  # "Sports" | "TCG" | "Other"
    game: str  # e.g., "Baseball", "Pokemon"
    category: str  # e.g., "Base", "Insert", "Promo", "Special"
    checklist_source: str
    ai_model: str
    ai_version: str
    ingested_at: str  # ISO-8601 date-time string
    year: Optional[int] = None
    manufacturer: Optional[str] = None
    manufacturer_set: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------- Variants (parallels) ----------

@dataclass
class Variant:
    variant_name: str
    serial_numbered: bool = False
    serial_max: Optional[int] = None
    print_run: Optional[int] = None
    exclusive_to: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Variant":
        return cls(
            variant_name=str(data["variant_name"]),
            serial_numbered=bool(data.get("serial_numbered", False)),
            serial_max=data.get("serial_max"),
            print_run=data.get("print_run"),
            exclusive_to=data.get("exclusive_to"),
        )


# ---------- Normalized card representation ----------

@dataclass
class Card:
    card_number: str
    card_name: str
    subset: Optional[str] = None
    team: Optional[str] = None
    position: Optional[str] = None
    rookie_card: bool = False
    rarity: Optional[str] = None
    language: Optional[str] = "English"
    variants: List[Variant] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "card_number": self.card_number,
            "card_name": self.card_name,
            "subset": self.subset,
            "team": self.team,
            "position": self.position,
            "rookie_card": self.rookie_card,
            "rarity": self.rarity,
            "language": self.language,
            "variants": [v.to_dict() for v in self.variants],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Card":
        raw_variants = data.get("variants") or []
        return cls(
            card_number=str(data["card_number"]),
            card_name=str(data["card_name"]),
            subset=data.get("subset"),
            team=data.get("team"),
            position=data.get("position"),
            rookie_card=bool(data.get("rookie_card", False)),
            rarity=data.get("rarity"),
            language=data.get("language", "English"),
            variants=[
                v if isinstance(v, Variant) else Variant.from_dict(v)
                for v in raw_variants
            ],
        )


# ---------- Unified checklist artifact ----------

@dataclass
class UnifiedChecklist:
    metadata: Metadata
    cards: List[Card] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata.to_dict(),
            "cards": [c.to_dict() for c in self.cards],
        }
