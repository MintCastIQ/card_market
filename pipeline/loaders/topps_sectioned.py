import re

from pipeline.loaders.base import append_or_merge_card
from pipeline.universe.models import Card, Metadata, SubsetInfo

_DISCLAIMER_RE = re.compile(
    r"(?:subject\s+to\s+change|checklists?\s+provided\s+by|odds\s+may\s+vary|\.$)",
    re.IGNORECASE,
)
_BOX_ONLY_NOTE_RE = re.compile(
    r"^(?:hobby|jumbo|retail|super\s*box|mega\s*box|fanatics(?:\s+box)?|silver\s+pack)"
    r"(?:\s*/\s*(?:hobby|jumbo|retail|super\s*box|mega\s*box|fanatics(?:\s+box)?|silver\s+pack))*"
    r"(?:\s+(?:only|exclusive|boxloader))?\s*$",
    re.IGNORECASE,
)

_EXCLUSIVE_NOTE_RE = re.compile(r"\bexclusive\s*$", re.IGNORECASE)
_HEADER_CELL_TOKENS = {"card", "card #", "card number", "number", "#"}
_DISTRIBUTION_NOTE_RE = re.compile(
        r"^(?:hobby|jumbo|retail|super\s*box|mega\s*box|blaster|hanger|fat\s+pack|silver\s+pack|fanatics|exclusive|subject\s+to\s+change)\b",
        re.IGNORECASE,
    )


class ToppsSectionedSpreadsheetParser:
    """
    Structural parser strategy for Topps Checklist Insider sectioned sheets:
      [card_number, card_name, team, tag]
    Uses next-row structural lookahead so category banners (single-cell rows
    followed by another heading) are skipped cleanly while real subsets named
    'BASE' or 'MIINI EXCLUSIVES' (followed directly by card rows) are preserved.
    """

    name = "topps_sectioned"

    def can_parse(self, rows: list[list[str]]) -> bool:
        for row in rows[:25]:
            c0, c1, _, _, _ = row
            if c0 and c1 and c0.lower() not in _HEADER_CELL_TOKENS:
                return True
        return False

    

    @staticmethod
    def _is_single_cell_row(row: list[str]) -> bool:
        c0, c1, c2, c3, _ = row
        if not c0 or c2 or c3:
            return False
        if not c1:
            return True
        return bool(_DISTRIBUTION_NOTE_RE.match(c1.strip()))

    @classmethod
    def _is_note_row(cls, text: str) -> bool:
        low = text.lower().strip()
        if low in _HEADER_CELL_TOKENS:
            return True
        if _DISCLAIMER_RE.search(text):
            return True
        if _BOX_ONLY_NOTE_RE.match(text):
            return True
        return bool(_EXCLUSIVE_NOTE_RE.search(text))



    def parse(
        self,
        rows: list[list[str]],
        metadata: Metadata,
        only_subsets: list[str] | None = None,
    ) -> tuple[list[SubsetInfo], list[Card]]:
        # Filter out completely empty rows first so next-row lookahead is exact
        non_empty = [r for r in rows if any(r[:4])]

        target_filter = (
            {s.strip().lower() for s in only_subsets if s.strip()}
            if only_subsets
            else None
        )

        subsets_out: list[SubsetInfo] = []
        all_cards: list[Card] = []

        current_subset: str | None = None
        current_cards: list[Card] = []

        def flush_subset() -> None:
            nonlocal current_subset, current_cards
            if current_subset and current_cards and (target_filter is None or current_subset.lower() in target_filter):
                subsets_out.append(
                    SubsetInfo(subset_name=current_subset, parallels=[])
                )
                all_cards.extend(current_cards)
            current_subset = None
            current_cards = []

        for idx, row in enumerate(non_empty):
            c0, c1, c2, c3, _ = row

            if self._is_single_cell_row(row):
                if self._is_note_row(c0):
                    continue

                # Structural lookahead: if the next non-empty row is ALSO a single-cell
                # non-note heading (e.g. 'INSERT' -> 'MINI ARTIST ORIGINALS'), then `c0`
                # is a category banner rather than a card-bearing subset.
                if idx + 1 < len(non_empty):
                    nxt = non_empty[idx + 1]
                    if self._is_single_cell_row(nxt) and not self._is_note_row(nxt[0]):
                        continue

                if current_subset and c0.lower() == current_subset.lower():
                    continue
                flush_subset()
                current_subset = c0
                continue

            if current_subset is None or not c1:
                continue
            if c0.lower() in _HEADER_CELL_TOKENS:
                continue

            card_num = c0 if c0 else str(len(current_cards) + 1)
            team = (
                None
                if (not c2 or c2.lower() == current_subset.lower())
                else c2
            )
            tag_low = c3.lower()
            is_rc = "rookie" in tag_low or tag_low == "rc"
            rarity = c3 if c3 and not is_rc else None

            card = Card(
                card_number=card_num,
                card_name=c1,
                subset=current_subset,
                team=team,
                position=None,
                rookie_card=is_rc,
                rarity=rarity,
                language="English",
            )
            append_or_merge_card(current_cards, card)

        flush_subset()
        return subsets_out, all_cards
