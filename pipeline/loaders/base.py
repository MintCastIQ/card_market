from collections import defaultdict
from typing import Protocol

from pipeline.universe.models import Card, Metadata, SubsetInfo

class SpreadsheetParser(Protocol):
    """Contract implemented by each manufacturer spreadsheet parser strategy."""

    name: str

    def can_parse(self, rows: list[list[str]]) -> bool:
        """Return True if this parser recognizes the sheet's column/row structure."""
        ...

    def parse(
        self,
        rows: list[list[str]],
        metadata: Metadata,
        only_subsets: list[str] | None = None,
    ) -> tuple[list[SubsetInfo], list[Card]]:
        """Extract normalized (subsets, cards) from padded 5-column rows."""
        ...

def append_or_merge_card(cards: list[Card], new_card: Card) -> None:
    """Merge consecutive rows sharing `card_number` (e.g., combo/dual/triple cards)."""
    if cards and cards[-1].card_number == new_card.card_number:
        prev = cards[-1]
        if new_card.card_name not in prev.card_name.split(" / "):
            prev.card_name = f"{prev.card_name} / {new_card.card_name}"
        if new_card.team and prev.team and new_card.team != prev.team:
            if new_card.team not in prev.team.split(" / "):
                prev.team = f"{prev.team} / {new_card.team}"
        elif new_card.team and not prev.team:
            prev.team = new_card.team
        prev.rookie_card = prev.rookie_card or new_card.rookie_card
        return
    cards.append(new_card)

def group_variant_sets_by_signature(
    ordered_names: list[str],
    signatures: dict[str, tuple[tuple[str, str], ...]],
) -> tuple[list[str], dict[str, list[tuple[str, str]]]]:
    """
    Group variant set names under their root base subset name:
      1. Match each name to its shortest root prefix present in `ordered_names`.
      2. Collapse remaining uncolored-base omissions sharing signature and prefix.
    """
    candidates_shortest = sorted(set(ordered_names), key=len)
    root_of: dict[str, tuple[str, str]] = {}

    for raw_name in ordered_names:
        for candidate in candidates_shortest:
            if len(candidate) >= len(raw_name):
                break
            for sep in (" - ", " "):
                if raw_name.startswith(candidate + sep):
                    label = raw_name[len(candidate) + len(sep) :].strip()
                    root_of[raw_name] = (candidate, label)
                    break
            if raw_name in root_of:
                break

    base_names: list[str] = []
    variants_by_base: dict[str, list[tuple[str, str]]] = {}
    leftovers: list[str] = []

    for raw_name in ordered_names:
        if raw_name in root_of:
            parent, label = root_of[raw_name]
            if parent not in variants_by_base:
                base_names.append(parent)
                variants_by_base[parent] = []
            variants_by_base[parent].append((label, raw_name))
        elif any(p == raw_name for p, _ in root_of.values()):
            if raw_name not in variants_by_base:
                base_names.append(raw_name)
                variants_by_base[raw_name] = []
        else:
            leftovers.append(raw_name)

    by_sig_and_first: dict[tuple[tuple[tuple[str, str], ...], str], list[str]] = defaultdict(list)
    for name in leftovers:
        sig = signatures.get(name, ())
        words = name.split()
        key = (sig, words[0].lower()) if (sig and len(words) >= 2) else ((), name.lower())
        by_sig_and_first[key].append(name)

    for group in by_sig_and_first.values():
        if len(group) >= 2:
            split_words = [g.split() for g in group]
            prefix: list[str] = []
            for tokens in zip(*split_words):
                if len({t.lower() for t in tokens}) == 1:
                    prefix.append(tokens[0])
                else:
                    break
            if prefix and all(len(w) > len(prefix) for w in split_words):
                base_label = " ".join(prefix)
                if base_label not in variants_by_base:
                    base_names.append(base_label)
                    variants_by_base[base_label] = []
                for name in group:
                    suffix = name[len(base_label) :].lstrip(" -").strip()
                    variants_by_base[base_label].append((suffix, name))
                continue

        for name in group:
            if name not in variants_by_base:
                base_names.append(name)
                variants_by_base[name] = []

    for base_label in list(base_names):
        if base_label in signatures or not variants_by_base.get(base_label):
            continue
        first_raw = variants_by_base[base_label][0][1]
        first_sig = signatures.get(first_raw)
        for other in list(base_names):
            if other == base_label or other not in signatures:
                continue
            if not other.startswith(base_label + " "):
                continue
            if signatures.get(other) != first_sig:
                continue
            suffix = other[len(base_label) :].lstrip(" -").strip()
            variants_by_base[base_label].append((suffix, other))
            for child_label, child_raw in variants_by_base.pop(other):
                variants_by_base[base_label].append((f"{suffix} {child_label}", child_raw))
            base_names.remove(other)

    return base_names, variants_by_base

