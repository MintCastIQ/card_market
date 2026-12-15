import json
from typing import Any

from pipeline.config import CONFIG
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata


class LLMSubsetChunker:
    """
    Uses `mintcastiq-checklist-chunker` with window-relative 1..N line numbers
    to detect exact subset boundaries and slice original lines deterministically.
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

    def _build_windows(self, lines: list[str]) -> list[list[str]]:
        """Group non-empty lines into token-safe windows."""
        windows: list[list[str]] = []
        current_lines: list[str] = []

        for line in lines:
            # Measure token budget including the window-relative "N: " prefix
            next_idx = len(current_lines) + 1
            numbered_candidate = f"{next_idx}: {line}"
            existing_numbered = [
                f"{i}: {existing}" for i, existing in enumerate(current_lines, start=1)
            ]
            candidate_text = "\n".join(existing_numbered + [numbered_candidate])

            if (
                self.token_chunker.count_tokens(candidate_text)
                > self.token_chunker.max_tokens
                and current_lines
            ):
                windows.append(current_lines)
                current_lines = [line]
            else:
                current_lines.append(line)

        if current_lines:
            windows.append(current_lines)
        return windows

    def split_into_subset_blocks(
        self, raw: str, metadata: Metadata
    ) -> list[tuple[str | None, str]]:
        lines = [line for line in raw.splitlines() if line.strip()]
        if not lines:
            return []

        windows = self._build_windows(lines)
        merged_blocks: list[tuple[str | None, str]] = []
        active_subset: str | None = None

        for window_lines in windows:
            win_len = len(window_lines)
            numbered_window = "\n".join(
                f"{idx}: {line}" for idx, line in enumerate(window_lines, start=1)
            )
            payload = json.dumps(
                {
                    "metadata": metadata.to_dict(),
                    "active_subset_hint": active_subset,
                    "total_lines": win_len,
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

            cursor = 1
            for rng in raw_ranges:
                if not isinstance(rng, dict):
                    continue
                s_name = rng.get("subset_name") or active_subset
                try:
                    start_line = max(cursor, int(rng["start_line"]))
                    end_line = min(win_len, int(rng["end_line"]))
                except (KeyError, TypeError, ValueError):
                    continue

                if end_line < start_line:
                    continue

                slice_text = "\n".join(window_lines[start_line - 1 : end_line])
                if merged_blocks and merged_blocks[-1][0] == s_name:
                    prev_name, prev_text = merged_blocks[-1]
                    merged_blocks[-1] = (prev_name, f"{prev_text}\n{slice_text}")
                else:
                    merged_blocks.append((s_name, slice_text))

                if s_name:
                    active_subset = s_name
                cursor = end_line + 1

            # Safety net: preserve any remaining trailing lines in this window
            if cursor <= win_len:
                tail_text = "\n".join(window_lines[cursor - 1 : win_len])
                if merged_blocks and merged_blocks[-1][0] == active_subset:
                    prev_name, prev_text = merged_blocks[-1]
                    merged_blocks[-1] = (prev_name, f"{prev_text}\n{tail_text}")
                else:
                    merged_blocks.append((active_subset, tail_text))

        return merged_blocks
