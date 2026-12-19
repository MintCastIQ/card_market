from collections import Counter
from typing import Any

from pipeline.db.text_normalizer import split_entity_names

def print_dry_run_summary(unified_checklist: dict[str, Any]) -> None:
    """Print per-subset counts, sample cards, and distinct teams without touching the DB."""
    subsets = unified_checklist.get("subsets", [])
    cards = unified_checklist.get("cards", [])
    card_counts: Counter[str] = Counter()
    first_card_by_subset: dict[str, dict[str, Any]] = {}
    distinct_teams: Counter[str] = Counter()

    for card in cards:
        sub = card.get("subset") or "<None>"
        card_counts[sub] += 1
        if sub not in first_card_by_subset:
            first_card_by_subset[sub] = card
        raw_team = card.get("team")
        if raw_team and raw_team.strip():
            for part in split_entity_names(raw_team):
                distinct_teams[part] += 1

    print(f"\n[DryRun] Subsets detected: {len(subsets)} | Total cards: {len(cards)}")
    print(f"{'#':>3}  {'Subset':<48} {'Cards':>6}  Sample")
    print("-" * 96)
    for idx, sub_obj in enumerate(subsets, start=1):
        name = sub_obj["subset_name"]
        sample = first_card_by_subset.get(name)
        sample_str = (
            f"#{sample['card_number']} {sample['card_name']} ({sample.get('team') or '-'})"
            if sample
            else "<empty>"
        )
        print(f"{idx:>3}  {name:<48} {card_counts[name]:>6}  {sample_str}")

    print(f"\n[DryRun] Distinct team tokens ({len(distinct_teams)}):")
    for team_name, count in sorted(distinct_teams.items()):
        print(f"  - {team_name} ({count})")
