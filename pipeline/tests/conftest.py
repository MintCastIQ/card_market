import os
from datetime import UTC, datetime
from typing import Any

import pytest

from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata
from pipeline.universe.orchestrator import IngestionOrchestrator
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.transformer import ChunkTransformer

from pipeline.config import CONFIG


class FakeLLMClient:
    """
    Deterministic mock LLM client for fast unit tests.
    Simulates Open WebUI responses for both:
      - mintcastiq-checklist-preprocess
      - mintcastiq-checklist-parse
    """

    def __init__(self) -> None:
        self.model = CONFIG.preprocess_model
        self.calls: list[dict[str, Any]] = []

    def set_model(self, model_name: str) -> None:
        self.model = model_name

    def run_prompt(
        self,
        input_text: str,
        prompt: str | None = None,
        json_mode: bool = True,
        model: str | None = None,
    ) -> dict[str, Any]:
        active_model = model or self.model
        self.calls.append(
            {
                "model": active_model,
                "prompt": prompt,
                "input_text": input_text,
                "json_mode": json_mode,
            }
        )

        if active_model == CONFIG.preprocess_model:
            return {"normalized_text": input_text.strip()}

        return {
            "subsets": [
                {
                    "subset_name": "Base",
                    "parallels": [
                        {
                            "parallel_name": "Silver Prizm",
                            "serial_numbered": False,
                            "serial_max": None,
                            "print_run": None,
                            "exclusive_to": None,
                        }
                    ],
                },
                {"subset_name": "Stars of MLB", "parallels": []},
            ],
            "cards": [
                {
                    "card_number": "1",
                    "card_name": "Christian Moore",
                    "subset": "Base",
                    "team": "Los Angeles Angels",
                    "position": "2B",
                    "rookie_card": True,
                    "rarity": None,
                    "language": "English",
                },
                {
                    "card_number": "SMLB-1",
                    "card_name": "Shohei Ohtani",
                    "subset": "Stars of MLB",
                    "team": "Los Angeles Dodgers",
                    "position": "DH",
                    "rookie_card": False,
                    "rarity": None,
                    "language": "English",
                },
            ],
        }




@pytest.fixture
def sample_metadata() -> Metadata:
    """Immutable release-level metadata (no subset or set_name)."""
    return Metadata(
        card_type="Sports",
        game="Baseball",
        category="Base",
        checklist_source="2025_panini_select_baseball.txt",
        ai_model=CONFIG.parse_model,
        ai_version=CONFIG.ai_version,
        ingested_at=datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC).isoformat(),
        year=2025,
        manufacturer="Panini",
        manufacturer_set="Select",
    )


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()




@pytest.fixture
def chunker() -> ChecklistChunker:
    return ChecklistChunker(max_tokens=CONFIG.chunk_max_tokens)



@pytest.fixture
def preprocessor(fake_llm) -> ChecklistPreprocessor:
    return ChecklistPreprocessor(fake_llm, model_name=CONFIG.preprocess_model)

@pytest.fixture
def transformer(fake_llm) -> ChunkTransformer:
    return ChunkTransformer(fake_llm, model_name=CONFIG.parse_model)

@pytest.fixture(scope="session")
def live_llm() -> LLMClient:
    return LLMClient(
        base_url=CONFIG.base_url,
        api_key=CONFIG.api_key,
        default_model=CONFIG.preprocess_model,
    )


@pytest.fixture
def orchestrator(preprocessor, chunker, transformer) -> IngestionOrchestrator:
    return IngestionOrchestrator(preprocessor, chunker, transformer)
