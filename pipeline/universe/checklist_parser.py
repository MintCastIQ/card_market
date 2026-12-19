import html
import re
from dataclasses import dataclass, field
from enum import Enum, auto

from pipeline.universe.models import Card


class LineTag(Enum):
    SUBSET_HEADER = auto()
    COUNT = auto()
    PARALLEL_HEADER = auto()
    PARALLEL_ITEM = auto()
    CARD_LINE = auto()
    UNNUMBERED_CARD = auto()
    REMOVE = auto()

_CARD_COUNT_RE = re.compile(
    r"^(\d+)\s+(?:cards?|pins?|coins?|patches?|stamps?)\.?$", re.IGNORECASE
)
_PARALLELS_HEADER_RE = re.compile(r"^(?:parallels?|versions?):?$", re.IGNORECASE)
_PROMO_LINE_RE = re.compile(r"\bon\s+ebay\s*$", re.IGNORECASE)
_CATEGORY_BANNERS = {
    "base",
    "autographs",
    "memorabilia",
    "memorabilia cards",
    "inserts",
    "variations",
}

_BUYBACK_LINE_RE = re.compile(
    r"^(?P<yr>19\d{2}|20\d{2})\s+(?P<brand>[A-Za-z]+)\s+(?P<player>.+?)\s+Card\s+#(?P<cnum>[A-Za-z0-9-]+)\s*(?:\([^)]*\))?(?P<rest>.*)$",
    re.IGNORECASE,
)
_CARD_LINE_RE = re.compile(
    r"^(?P<num>(?:[A-Z0-9]{1,8}-[A-Z0-9]{1,8}|\d+[A-Za-z]?))\s+(?P<rest>.+)$"
)
_NON_CARD_PREFIX_RE = re.compile(
    r"^\d+\s*(?:/\s*\d+|:\s*\d+|per\s+(?:pack|box|case|tin|blaster|hanger|mega)|copies\s+each\b|tickets?\s+to\b)",
    re.IGNORECASE,
)
_NAME_SUFFIX_END_RE = re.compile(r"\b(?:Jr|Sr|St)\.$", re.IGNORECASE)
_EDITORIAL_NOTE_RE = re.compile(
    r"^(?!\d+\s+(?:cards?|pins?|coins?|patches?|stamps?)\.$)[A-Za-z0-9\s\-–/:'’(),]+\.$"
)
_BOX_NOTE_RE = re.compile(
    r"(?:\b(?:box|packs?|case|tin|blaster|hanger|mega|fanatics|hobby|jumbo|retail|super)\s+only\b"
    r"|\bexclusive\b|^all\s+cards\s+are\b|^see\s+list|^no\s+base\b)",
    re.IGNORECASE,
)
_UNCOUNTED_SUBSET_RE = re.compile(
    r"(?:\bchecklist$|\bgifts?$|\bprizes?$|\bgiveaways?$|\bredemptions?$|\bvariations?$|\bautographs?$|\brelics?$)",
    re.IGNORECASE,
)
_SERIAL_SUFFIX_RE = re.compile(r"\s*/\s*\d+\s*$")
_RC_TOKEN_RE = re.compile(r"(?:\bRC\b|\(Rookie(?:\s+Card)?\))", re.IGNORECASE)

@dataclass
class ClassifiedLine:
    tag: LineTag
    text: str
    count_value: int | None = None

@dataclass
class ParsedSubsetBlock:
    subset_name: str
    expected_count: int | None = None
    raw_parallel_lines: list[str] = field(default_factory=list)
    cards: list[Card] = field(default_factory=list)
    ambiguous_lines: list[str] = field(default_factory=list)
    has_numbered_cards: bool = False

class DeterministicChecklistParser:
    """
    Two-pass deterministic checklist parser:
      Pass 1: Classify every line into explicit LineTag tokens.
      Pass 2: Assemble classified tokens into ParsedSubsetBlock objects, merging
              consecutive multi-line cards sharing a card_number (e.g. League Leaders)
              and normalizing buyback card rows.
    """

    @staticmethod
    def _is_card_syntax(line: str) -> bool:
        if len(line.split()) < 3:
            return False
        if _NON_CARD_PREFIX_RE.match(line):
            return False
        return bool(_BUYBACK_LINE_RE.match(line) or _CARD_LINE_RE.match(line))

    @classmethod
    def classify_lines(cls, raw: str) -> list[ClassifiedLine]:
        raw_lines = [
            re.sub(r"[ \t]+", " ", html.unescape(line)).strip()
            for line in raw.splitlines()
        ]
        # Pass 1a: Pre-filter blank lines, promos, banners, and editorial/exclusivity notes
        filtered: list[str] = []
        for s in raw_lines:
            if not s:
                continue
            low = s.lower()
            if (
                low in _CATEGORY_BANNERS
                or _PROMO_LINE_RE.search(s)
                or ("master card" in low and "list" in low)
                or _BOX_NOTE_RE.search(s)
                or (_EDITORIAL_NOTE_RE.match(s) and not _NAME_SUFFIX_END_RE.search(s))
            ):
                continue
            filtered.append(s)

        # Pass 1b: Tag remaining structural lines
        tagged: list[ClassifiedLine] = []
        in_parallels = False

        for idx, s in enumerate(filtered):
            m_count = _CARD_COUNT_RE.match(s)
            if m_count:
                in_parallels = False
                tagged.append(
                    ClassifiedLine(LineTag.COUNT, s, count_value=int(m_count.group(1)))
                )
            elif _PARALLELS_HEADER_RE.match(s):
                in_parallels = True
                tagged.append(ClassifiedLine(LineTag.PARALLEL_HEADER, s))
            elif idx + 1 < len(filtered) and _CARD_COUNT_RE.match(filtered[idx + 1]) or (
                not cls._is_card_syntax(s)
                and "," not in s
                and _UNCOUNTED_SUBSET_RE.search(s)
            ):
                in_parallels = False
                tagged.append(ClassifiedLine(LineTag.SUBSET_HEADER, s))
            elif cls._is_card_syntax(s):
                in_parallels = False
                tagged.append(ClassifiedLine(LineTag.CARD_LINE, s))
            elif in_parallels:
                tagged.append(ClassifiedLine(LineTag.PARALLEL_ITEM, s))
            elif "," in s and len(s.split()) >= 3:
                tagged.append(ClassifiedLine(LineTag.UNNUMBERED_CARD, s))
            else:
                if ":" in s or (s.endswith(".") and not _NAME_SUFFIX_END_RE.search(s)):
                    tagged.append(ClassifiedLine(LineTag.REMOVE, s))
                else:
                    tagged.append(ClassifiedLine(LineTag.UNNUMBERED_CARD, s))

        return tagged

    @staticmethod
    def _parse_standard_card(
        line: str, subset_name: str, fallback_num: str | None = None
    ) -> Card | None:
        m_bb = _BUYBACK_LINE_RE.match(line)
        if m_bb:
            card_num = f"{m_bb.group('yr')}-{m_bb.group('cnum').strip()}"
            player_part = m_bb.group("player").strip()
            rest = m_bb.group("rest").strip().lstrip(",").strip()
            team = (
                re.sub(r"\s*[–-]\s*Checklist\s*$", "", rest, flags=re.IGNORECASE).strip()
                or None
            )
            return Card(
                card_number=card_num,
                card_name=player_part,
                subset=subset_name,
                team=team,
                position=None,
                rookie_card=False,
                rarity=None,
                language="English",
            )

        m = _CARD_LINE_RE.match(line)
        if m:
            card_num = m.group("num").strip()
            rest = m.group("rest").strip()
        elif fallback_num is not None:
            card_num = fallback_num
            rest = line.strip()
        else:
            return None

        rest = _SERIAL_SUFFIX_RE.sub("", rest).strip()
        is_rc = bool(_RC_TOKEN_RE.search(rest))
        rest = _RC_TOKEN_RE.sub("", rest).strip(" ,-")

        if "," in rest:
            name_part, team_part = rest.split(",", 1)
            card_name = name_part.strip()
            team = team_part.strip() or None
        elif " - " in rest:
            name_part, team_part = rest.split(" - ", 1)
            card_name = name_part.strip()
            team = team_part.strip() or None
        else:
            card_name = rest.strip()
            team = None

        if team is not None:
            team = (
                re.sub(r"\s*[–-]\s*Checklist\s*$", "", team, flags=re.IGNORECASE).strip()
                or None
            )

        if not card_name:
            return None

        return Card(
            card_number=card_num,
            card_name=card_name,
            subset=subset_name,
            team=team,
            position=None,
            rookie_card=is_rc,
            rarity=None,
            language="English",
        )

    @staticmethod
    def _append_or_merge_card(block: ParsedSubsetBlock, card: Card) -> None:
        """
        Merge consecutive rows sharing the exact same card_number (e.g., 3-player
        League Leaders cards printed across 3 lines in Topps checklists) into one
        multi-player Card record.
        """
        if block.cards and block.cards[-1].card_number == card.card_number:
            prev = block.cards[-1]
            if card.card_name not in prev.card_name.split(" / "):
                prev.card_name = f"{prev.card_name} / {card.card_name}"
            if card.team and prev.team and card.team != prev.team:
                if card.team not in prev.team.split(" / "):
                    prev.team = f"{prev.team} / {card.team}"
            elif card.team and not prev.team:
                prev.team = card.team
            prev.rookie_card = prev.rookie_card or card.rookie_card
            return

        block.cards.append(card)

    def parse(self, raw: str) -> list[ParsedSubsetBlock]:
        tagged = self.classify_lines(raw)
        blocks: list[ParsedSubsetBlock] = []
        current: ParsedSubsetBlock | None = None

        i = 0
        while i < len(tagged):
            item = tagged[i]

            if item.tag == LineTag.SUBSET_HEADER:
                # Skip top-level wrappers (e.g., Panini "Base Set" -> "300 cards" -> "Base Set - Concourse" -> "100 cards")
                if (
                    i + 3 < len(tagged)
                    and tagged[i + 1].tag == LineTag.COUNT
                    and tagged[i + 2].tag == LineTag.SUBSET_HEADER
                    and tagged[i + 3].tag == LineTag.COUNT
                ):
                    i += 2
                    continue

                expected = (
                    tagged[i + 1].count_value
                    if (i + 1 < len(tagged) and tagged[i + 1].tag == LineTag.COUNT)
                    else None
                )
                current = ParsedSubsetBlock(
                    subset_name=item.text,
                    expected_count=expected,
                )
                blocks.append(current)
                i += 2 if expected is not None else 1
                continue

            if current is None or item.tag in (
                LineTag.REMOVE,
                LineTag.PARALLEL_HEADER,
                LineTag.COUNT,
            ):
                i += 1
                continue

            if item.tag == LineTag.PARALLEL_ITEM:
                current.raw_parallel_lines.append(item.text)
            elif item.tag == LineTag.CARD_LINE:
                current.has_numbered_cards = True
                card = self._parse_standard_card(item.text, current.subset_name)
                if card is not None:
                    self._append_or_merge_card(current, card)
                else:
                    current.ambiguous_lines.append(item.text)
            elif item.tag == LineTag.UNNUMBERED_CARD:
                fallback_num = str(len(current.cards) + 1)
                if (
                    ("," in item.text or not current.has_numbered_cards)
                    and (card := self._parse_standard_card(
                        item.text, current.subset_name, fallback_num=fallback_num
                    )) is not None
                ):
                    current.cards.append(card)

            i += 1

        # Drop empty uncounted banners (e.g. "75 Years Of Topps Gifts" with 0 cards)
        return [b for b in blocks if b.cards or b.expected_count is not None]
