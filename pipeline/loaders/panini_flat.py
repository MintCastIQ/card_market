from pipeline.loaders.base import (
    append_or_merge_card,
    group_variant_sets_by_signature,
)
from pipeline.universe.models import Card, Metadata, Parallel, SubsetInfo

_PANINI_HEADER_TOKENS = {"card set", "card #", "athlete", "team", "seq"}

class PaniniFlatSpreadsheetParser:
    """Parser for Panini flat 5-column sheets: [CARD SET, CARD #, ATHLETE, TEAM, SEQ]."""

    name = "panini_flat"

    def can_parse(self, rows: list[list[str]]) -> bool:
        for row in rows[:15]:
            norm = {c.lower().strip() for c in row if c.strip()}
            if {"card set", "athlete"}.issubset(norm) or _PANINI_HEADER_TOKENS.issubset(norm):
                return True
        return False

    @staticmethod
    def _build_card(
        row: list[str], subset_name: str, fallback_num: str
    ) -> Card:
        _, c_num, athlete, team, seq = row
        return Card(
            card_number=c_num or fallback_num,
            card_name=athlete,
            subset=subset_name,
            team=team or None,
            position=None,
            rookie_card=False,
            rarity=f"/{seq}" if seq.isdigit() else None,
            language="English",
        )

    def parse(
        self,
        rows: list[list[str]],
        metadata: Metadata,
        only_subsets: list[str] | None = None,
    ) -> tuple[list[SubsetInfo], list[Card]]:
        grouped: dict[str, list[list[str]]] = {}
        ordered_sets: list[str] = []

        for row in rows:
            c_set, c_num, athlete, _, _ = row
            if not c_set or not athlete:
                continue
            if c_set.lower() == "card set" and c_num.lower() in {"card #", "card number", "#"}:
                continue
            if c_set not in grouped:
                grouped[c_set] = []
                ordered_sets.append(c_set)
            grouped[c_set].append(row)

        signatures = {
            name: tuple(
                (r[1].strip().lower(), r[2].strip().lower())
                for r in grouped[name]
            )
            for name in ordered_sets
        }
        base_subsets, variants_by_base = group_variant_sets_by_signature(
            ordered_sets, signatures
        )

        target_filter = (
            {s.strip().lower() for s in only_subsets if s.strip()}
            if only_subsets
            else None
        )
        subsets_out: list[SubsetInfo] = []
        all_cards: list[Card] = []

        for base_name in base_subsets:
            if target_filter is not None and base_name.lower() not in target_filter:
                continue

            variants = variants_by_base.get(base_name, [])
            parallels_list: list[Parallel] = []
            for p_name, raw_variant_key in variants:
                variant_rows = grouped[raw_variant_key]
                seq_vals = {
                    int(r[4]) for r in variant_rows if r[4].isdigit()
                }
                serial_max = max(seq_vals) if seq_vals else None
                per_card_serial: dict[str, int | None] = {}
                for r in variant_rows:
                    c_num = r[1].strip()
                    if not c_num:
                        continue
                    row_seq = int(r[4]) if r[4].isdigit() else None
                    if c_num not in per_card_serial or (
                        row_seq is not None and per_card_serial[c_num] is None
                    ):
                        per_card_serial[c_num] = row_seq

                par_obj = Parallel(
                    parallel_name=p_name,
                    serial_numbered=serial_max is not None,
                    serial_max=serial_max,
                    print_run=serial_max,
                    exclusive_to="FOTL" if "fotl" in p_name.lower() else None,
                )
                setattr(par_obj, "has_explicit_card_parallels", True)
                setattr(
                    par_obj,
                    "card_entries",
                    [
                        {"card_number": cn, "serial_max": smax}
                        for cn, smax in per_card_serial.items()
                    ],
                )
                parallels_list.append(par_obj)

            subsets_out.append(
                SubsetInfo(subset_name=base_name, parallels=parallels_list)
            )

            primary_rows = (
                grouped[base_name]
                if base_name in grouped
                else (grouped[variants[0][1]] if variants else [])
            )
            base_cards: list[Card] = []
            seen_nums: set[str] = set()

            for r in primary_rows:
                card = self._build_card(r, base_name, str(len(base_cards) + 1))
                seen_nums.add(card.card_number)
                append_or_merge_card(base_cards, card)

            for _, raw_variant_key in variants:
                for r in grouped[raw_variant_key]:
                    c_num = r[1].strip()
                    if c_num and c_num not in seen_nums:
                        seen_nums.add(c_num)
                        base_cards.append(
                            self._build_card(r, base_name, str(len(base_cards) + 1))
                        )

            all_cards.extend(base_cards)

        return subsets_out, all_cards
