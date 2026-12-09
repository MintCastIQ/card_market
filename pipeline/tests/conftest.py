import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import pytest

from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata
from pipeline.universe.orchestrator import IngestionOrchestrator
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.transformer import ChunkTransformer


class FakeLLMClient:
    """
    Deterministic mock LLM client for fast unit tests.
    Simulates Open WebUI responses for both:
      - mintcastiq-checklist-preprocess
      - mintcastiq-checklist-parse
    """

    def __init__(self) -> None:
        self.model = "mintcastiq-checklist-preprocess"
        self.calls: list[Dict[str, Any]] = []

    def set_model(self, model_name: str) -> None:
        self.model = model_name

    def run_prompt(
        self,
        input_text: str,
        prompt: Optional[str] = None,
        json_mode: bool = True,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        active_model = model or self.model
        self.calls.append(
            {
                "model": active_model,
                "prompt": prompt,
                "input_text": input_text,
                "json_mode": json_mode,
            }
        )

        if active_model == "mintcastiq-checklist-preprocess":
            return {"normalized_text": input_text.strip()}

        # Simulate mintcastiq-checklist-parse extracting subset + cards from chunk
        return {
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
                    "variants": [
                        {
                            "variant_name": "Silver Prizm",
                            "serial_numbered": False,
                            "serial_max": None,
                            "print_run": None,
                            "exclusive_to": None,
                        }
                    ],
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
                    "variants": [],
                },
            ]
        }


@pytest.fixture
def sample_metadata() -> Metadata:
    """Immutable release-level metadata (no subset or set_name)."""
    return Metadata(
        card_type="Sports",
        game="Baseball",
        category="Base",
        checklist_source="2025_panini_select_baseball.txt",
        ai_model="mintcastiq-checklist-parse",
        ai_version="1.0",
        ingested_at=datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc).isoformat(),
        year=2025,
        manufacturer="Panini",
        manufacturer_set="Select",
    )


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def chunker() -> ChecklistChunker:
    return ChecklistChunker(max_tokens=1500)


@pytest.fixture
def preprocessor(fake_llm) -> ChecklistPreprocessor:
    return ChecklistPreprocessor(fake_llm, model_name="mintcastiq-checklist-preprocess")


@pytest.fixture
def transformer(fake_llm) -> ChunkTransformer:
    return ChunkTransformer(fake_llm, model_name="mintcastiq-checklist-parse")


@pytest.fixture
def orchestrator(preprocessor, chunker, transformer) -> IngestionOrchestrator:
    return IngestionOrchestrator(preprocessor, chunker, transformer)


@pytest.fixture(scope="session")
def live_llm() -> LLMClient:
    """Real Open WebUI client for @pytest.mark.integration tests."""
    return LLMClient(
        base_url=os.getenv("OPENWEBUI_BASE_URL", "http://192.168.1"),
        api_key=os.getenv("OPENWEBUI_API_KEY", ""),
        default_model="mintcastiq-checklist-preprocess",
    )
