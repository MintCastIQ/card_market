import json
from typing import Any

from pipeline.config import CONFIG
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata


class LLMSubsetChunker:
    """
    Uses `mintcastiq-checklist-chunker` to detect exact (start_line, end_line)
    subset boundaries and slices the original checklist lines deterministically.
    """

    def __init__(
        self,
        llm_client: LLMClient,
        token_chunker: ChecklistChunker | None = None,
        model_name: str = CONFIG.chunker_model,
    ) -> None:
        self.llm_client = llm_client
        self.token_chunker = token_chunker or ChecklistChunker(
            max_tokens=CONFIG.chunk_max_tokens
        )
        self.model_name = model_name

    def _build_numbered_windows(self, lines: list[str]) -> list[tuple[int, int, str]]:
        """Group 1-indexed lines into token-safe numbered windows."""
        windows: list[tuple[int, int, str]] = []
        current_lines: list[str] = []
        win_start = 1

        for idx, line in enumerate(lines, start=1):
            numbered = f"L{idx}: {line}"
            candidate = "\n".join(current_lines + [numbered])
            if (
                self.token_chunker.count_tokens(candidate)
                > self.token_chunker.max_tokens
                and current_lines
            ):
                windows.append((win_start, idx - 1, "\n".join(current_lines)))
                current_lines = [numbered]
                win_start = idx
            else:
                current_lines.append(numbered)

        if current_lines:
            windows.append((win_start, len(lines), "\n".join(current_lines)))
        return windows

    def split_into_subset_blocks(
        self, raw: str, metadata: Metadata
    ) -> list[tuple[str | None, str]]:
        lines = [line for line in raw.splitlines() if line.strip()]
        if not lines:
            return []

        windows = self._build_numbered_windows(lines)
        merged_blocks: list[tuple[str | None, str]] = []
        active_subset: str | None = None

        for win_start, win_end, numbered_window in windows:
            payload = json.dumps(
                {
                    "metadata": metadata.to_dict(),
                    "active_subset_hint": active_subset,
                    "numbered_window": numbered_window,
                },
                ensure_ascii=False,
            )
            response: Any = self.llm_client.run_prompt(
                input_text=payload,
                prompt=None,
                json_mode=True,
                model=self.model_name,
            )
            raw_ranges = response.get("ranges", []) if isinstance(response, dict) else []

            cursor = win_start
            for rng in raw_ranges:
                if not isinstance(rng, dict):
                    continue
                s_name = rng.get("subset_name") or active_subset
                try:
                    start_line = max(cursor, int(rng["start_line"]))
                    end_line = min(win_end, int(rng["end_line"]))
                except (KeyError, TypeError, ValueError):
                    continue

                if end_line < start_line:
                    continue

                slice_text = "\n".join(lines[start_line - 1 : end_line])
                if merged_blocks and merged_blocks[-1][0] == s_name:
                    prev_name, prev_text = merged_blocks[-1]
                    merged_blocks[-1] = (prev_name, f"{prev_text}\n{slice_text}")
                else:
                    merged_blocks.append((s_name, slice_text))

                if s_name:
                    active_subset = s_name
                cursor = end_line + 1

            # Safety net: never drop trailing lines in a window if the model stopped early
            if cursor <= win_end:
                tail_text = "\n".join(lines[cursor - 1 : win_end])
                if merged_blocks and merged_blocks[-1][0] == active_subset:
                    prev_name, prev_text = merged_blocks[-1]
                    merged_blocks[-1] = (prev_name, f"{prev_text}\n{tail_text}")
                else:
                    merged_blocks.append((active_subset, tail_text))

        return merged_blocks
