import json
import re
import time
from collections.abc import Callable
from typing import Any

import requests

from pipeline.config import CONFIG
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import (
    Card,
    Metadata,
    Parallel,
    SubsetInfo,
    UnifiedChecklist,
)
from pipeline.universe.transformer import ChunkTransformer

_SERIAL_RE = re.compile(r"/\s*(\d+)")
_CARD_COUNT_RE = re.compile(r"^(\d+)\s+(?:cards?|pins?|coins?|patches?|stamps?)\.?$", re.IGNORECASE)
_CATEGORY_BANNERS = {
    "base",
    "autographs",
    "memorabilia",
    "memorabilia cards",
    "inserts",
    "variations",
}
_BATCH_SIZE = 125

class ConversationOrchestrator:
    """
    Scripts a 2-step conversation against `mintcastiq-checklist-expert`:
      - Turn 1: Send the full checklist once in messages[0] and ask for all subset names.
      - Turns 2..N: Extract one subset per turn (slicing subsets > 125 cards into
        125-line blocks in Python so Qwen never duplicates or truncates ranges).
    """

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        model_name: str | None = None,
    ) -> None:
        self.llm_client = llm_client or LLMClient(
            base_url=CONFIG.base_url,
            api_key=CONFIG.api_key,
            default_model=CONFIG.expert_model,
        )
        self.model_name = model_name or getattr(
            CONFIG, "expert_model", "mintcastiq-checklist-expert"
        )

    @staticmethod
    def _extract_expected_counts(raw: str) -> dict[str, int]:
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        counts: dict[str, int] = {}
        for i, line in enumerate(lines):
            m = _CARD_COUNT_RE.match(line)
            if m and i > 0:
                counts[lines[i - 1]] = int(m.group(1))
        return counts

    @staticmethod
    def _slice_subset_section(raw: str, subset_name: str) -> list[str]:
        """Locate the exact raw lines belonging to `subset_name` until the next subset header."""
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        target_low = subset_name.strip().lower()
        start_idx: int | None = None

        for i, line in enumerate(lines):
            if line.lower() == target_low:
                start_idx = i
                break

        if start_idx is None:
            return []

        end_idx = len(lines)
        for j in range(start_idx + 2, len(lines)):
            if lines[j].lower() in _CATEGORY_BANNERS:
                end_idx = j
                break
            if j + 1 < len(lines) and _CARD_COUNT_RE.match(lines[j + 1]):
                end_idx = j
                break

        return lines[start_idx:end_idx]

    @staticmethod
    def _parse_parallel_entry(p: Any) -> Parallel | None:
        if isinstance(p, dict):
            name = p.get("parallel_name") or p.get("name") or p.get("p")
            if not name:
                return None
            return Parallel.from_dict({**p, "parallel_name": str(name).strip()})
        if isinstance(p, str) and p.strip():
            raw_str = p.strip()
            m = _SERIAL_RE.search(raw_str)
            serial_max = int(m.group(1)) if m else None
            clean_name = _SERIAL_RE.sub("", raw_str).strip(" -–")
            return Parallel(
                parallel_name=clean_name or raw_str,
                serial_numbered=serial_max is not None,
                serial_max=serial_max,
                print_run=serial_max,
                exclusive_to=None,
            )
        return None

    def _chat_turn(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        base = self.llm_client.base_url.rstrip("/")
        url = (
            f"{base}/chat/completions"
            if base.endswith("/api")
            else f"{base}/api/chat/completions"
        )
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.0,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.0, "think": False},
        }

        last_error: Exception | None = None
        for attempt in range(1, self.llm_client.max_retries + 1):
            try:
                resp = self.llm_client.session.post(
                    url,
                    json=payload,
                    timeout=(15, self.llm_client.timeout),
                )
                if resp.status_code >= 500:
                    print(
                        f"[ConversationOrchestrator] {resp.status_code} Server Error: {resp.text[:500]}",
                        flush=True,
                    )
                    resp.raise_for_status()
                if resp.status_code >= 400:
                    raise requests.HTTPError(
                        f"{resp.status_code} Client Error from {url}: {resp.text}",
                        response=resp,
                    )

                data = resp.json()
                usage = data.get("usage") or {}
                in_tok = int(usage.get("prompt_tokens") or 0)
                out_tok = int(usage.get("completion_tokens") or 0)
                print(
                    f"[ExpertTurn] model={self.model_name} | in={in_tok} | out={out_tok}",
                    flush=True,
                )
                raw_content = data["choices"][0]["message"]["content"]
                return self.llm_client._parse_json_resilient(raw_content, self.model_name)

            except (requests.ReadTimeout, requests.ConnectionError, requests.HTTPError) as err:
                if isinstance(err, requests.HTTPError) and err.response is not None:
                    if 400 <= err.response.status_code < 500:
                        raise
                last_error = err
                if attempt < self.llm_client.max_retries:
                    backoff = 2**attempt
                    print(
                        f"[ConversationOrchestrator] Attempt {attempt}/{self.llm_client.max_retries} failed "
                        f"({type(err).__name__}). Retrying in {backoff}s...",
                        flush=True,
                    )
                    time.sleep(backoff)

        raise RuntimeError(
            f"ConversationOrchestrator exhausted {self.llm_client.max_retries} attempts"
        ) from last_error

    @classmethod
    def _extract_parallels_and_cards(
        cls, parsed: dict[str, Any], subset_name: str
    ) -> tuple[list[Parallel], list[Card]]:
        parallels: list[Parallel] = []
        nested_raw_cards: list[Any] = []
        for item in parsed.get("subsets") or []:
            if not isinstance(item, dict):
                continue
            for raw_p in item.get("parallels") or []:
                p_obj = cls._parse_parallel_entry(raw_p)
                if p_obj is not None:
                    parallels.append(p_obj)
            if isinstance(item.get("cards"), list):
                nested_raw_cards.extend(item["cards"])

        raw_cards = parsed.get("cards") if isinstance(parsed.get("cards"), list) else []
        if not raw_cards and nested_raw_cards:
            raw_cards = nested_raw_cards

        cards: list[Card] = []
        for raw_card in raw_cards:
            card = ChunkTransformer._parse_card_entry(
                raw_card, fallback_subset=subset_name
            )
            if card is not None:
                card.subset = subset_name
                cards.append(card)
        return parallels, cards

    def run(
        self,
        raw: str,
        metadata: Metadata,
        only_subsets: list[str] | None = None,
        should_skip_subset: Callable[[str], bool] | None = None,
    ) -> dict[str, Any]:
        expected_counts = self._extract_expected_counts(raw)
        meta_json = json.dumps(metadata.to_dict(), ensure_ascii=False)
        checklist_msg = {
            "role": "user",
            "content": f"Release Metadata: {meta_json}\n\nFULL CHECKLIST:\n{raw}",
        }

        if only_subsets:
            subset_names = [s.strip() for s in only_subsets if s.strip()]
            print(
                f"[ExpertTurn] Targeted subsets ({len(subset_names)}): {subset_names}",
                flush=True,
            )
        else:
            turn1_q = {
                "role": "user",
                "content": (
                    "List every distinct subset name in this checklist in document order. "
                    'Return ONLY JSON: {"subsets": ["Subset 1", "Subset 2"]}'
                ),
            }
            discovery = self._chat_turn([checklist_msg, turn1_q])
            raw_subsets = (
                discovery.get("subsets", []) if isinstance(discovery, dict) else []
            )
            subset_names = []
            seen: set[str] = set()
            for s in raw_subsets:
                name = str(s).strip() if s is not None else ""
                if (
                    name
                    and name.lower() not in _CATEGORY_BANNERS
                    and name not in seen
                ):
                    subset_names.append(name)
                    seen.add(name)

            print(
                f"[ExpertTurn] Discovered {len(subset_names)} subsets: {subset_names}",
                flush=True,
            )

        all_cards: list[Card] = []
        subsets_out: list[SubsetInfo] = []

        for idx, subset_name in enumerate(subset_names, start=1):
            if should_skip_subset and should_skip_subset(subset_name):
                print(
                    f"[ExpertTurn {idx}/{len(subset_names)}] Skipping already-ingested subset: {subset_name}",
                    flush=True,
                )
                continue

            quoted_subset = json.dumps(subset_name, ensure_ascii=False)
            exp_total = expected_counts.get(subset_name)

            if exp_total and exp_total > _BATCH_SIZE:
                section_lines = self._slice_subset_section(raw, subset_name)
                if section_lines:
                    line_slices = [
                        section_lines[i : i + _BATCH_SIZE]
                        for i in range(0, len(section_lines), _BATCH_SIZE)
                    ]
                    subset_parallels: list[Parallel] = []
                    subset_cards: list[Card] = []
                    for b_idx, slice_block in enumerate(line_slices, start=1):
                        print(
                            f"[ExpertTurn {idx}/{len(subset_names)}] Extracting {subset_name} "
                            f"(slice {b_idx}/{len(line_slices)}: {len(slice_block)} lines)",
                            flush=True,
                        )
                        slice_msg = {
                            "role": "user",
                            "content": (
                                f"Release Metadata: {meta_json}\n"
                                f"SUBSET: {subset_name}\n\n"
                                + "\n".join(slice_block)
                            ),
                        }
                        turn_q = {
                            "role": "user",
                            "content": (
                                f"Extract all parallels (if present) and EVERY card row in this slice for {quoted_subset}. "
                                f'Return ONLY JSON: {{"subsets":[{{"subset_name":{quoted_subset},"parallels":}}],"cards":}}'
                            ),
                        }
                        parsed = self._chat_turn([slice_msg, turn_q])
                        b_par, b_cards = self._extract_parallels_and_cards(
                            parsed, subset_name
                        )
                        subset_parallels.extend(b_par)
                        subset_cards.extend(b_cards)

                    subsets_out.append(
                        SubsetInfo(subset_name=subset_name, parallels=subset_parallels)
                    )
                    all_cards.extend(subset_cards)
                    continue

            print(
                f"[ExpertTurn {idx}/{len(subset_names)}] Extracting subset: {subset_name}",
                flush=True,
            )
            turn_q = {
                "role": "user",
                "content": (
                    f"Extract all parallels and EVERY card for ONLY the exact heading {quoted_subset} "
                    f"(do NOT pull cards from similarly named subsets such as non-autograph, dual, or chrome versions). "
                    f'Return ONLY JSON: {{"subsets":[{{"subset_name":{quoted_subset},"parallels":}}],"cards":}}'
                ),
            }
            parsed = self._chat_turn([checklist_msg, turn_q])
            s_par, s_cards = self._extract_parallels_and_cards(
                parsed, subset_name
            )
            subsets_out.append(
                SubsetInfo(subset_name=subset_name, parallels=s_par)
            )
            all_cards.extend(s_cards)
            if not s_cards:
                print(
                    f"[ExpertTurn WARNING] 0 cards parsed for {subset_name!r}. "
                    f"Keys returned: {list(parsed.keys()) if isinstance(parsed, dict) else type(parsed)}",
                    flush=True,
                )

        unified = UnifiedChecklist(
            metadata=metadata,
            subsets=subsets_out,
            cards=all_cards,
        )
        return unified.to_dict()