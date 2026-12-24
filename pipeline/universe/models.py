from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass(frozen=True)
class Metadata:
    card_type: str
    game: str
    category: str
    checklist_source: str
    ai_model: str
    ai_version: str
    ingested_at: str
    year: int | None = None
    manufacturer: str | None = None
    manufacturer_set: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Parallel:
    parallel_name: str
    serial_numbered: bool = False
    serial_max: int | None = None
    print_run: int | None = None
    exclusive_to: str | None = None
    has_explicit_card_parallels: bool = False
    card_entries: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Parallel":
        return cls(
            parallel_name=str(data["parallel_name"]),
            serial_numbered=bool(data.get("serial_numbered", False)),
            serial_max=data.get("serial_max"),
            print_run=data.get("print_run"),
            exclusive_to=data.get("exclusive_to"),
            has_explicit_card_parallels=bool(
                data.get("has_explicit_card_parallels", False)
            ),
            card_entries=list(data.get("card_entries") or []),
        )



@dataclass
class SubsetInfo:
    subset_name: str | None
    parallels: list[Parallel] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "subset_name": self.subset_name,
            "parallels": [p.to_dict() for p in self.parallels],
        }


@dataclass
class Card:
    card_number: str
    card_name: str
    subset: str | None = None
    team: str | None = None
    position: str | None = None
    rookie_card: bool = False
    rarity: str | None = None
    language: str | None = "English"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Card":
        return cls(
            card_number=str(data["card_number"]),
            card_name=str(data["card_name"]),
            subset=data.get("subset"),
            team=data.get("team"),
            position=data.get("position"),
            rookie_card=bool(data.get("rookie_card", False)),
            rarity=data.get("rarity"),
            language=data.get("language", "English"),
        )


@dataclass
class UnifiedChecklist:
    metadata: Metadata
    subsets: list[SubsetInfo] = field(default_factory=list)
    cards: list[Card] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": self.metadata.to_dict(),
            "subsets": [s.to_dict() for s in self.subsets],
            "cards": [c.to_dict() for c in self.cards],
        }
