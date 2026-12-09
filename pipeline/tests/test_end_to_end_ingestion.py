import json
import jsonschema
import pytest

from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.transformer import ChunkTransformer
from pipeline.universe.orchestrator import IngestionOrchestrator


def test_end_to_end_ingestion_validates_against_checklist_schema(
    orchestrator, sample_metadata
):
    with open("schemas/json/checklist_schema.json", encoding="utf-8") as sf:
        schema = json.load(sf)

    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    result = orchestrator.run(raw, metadata=sample_metadata)

    # Confirm 100% JSON-serializable and strictly valid against checklist_schema.json
    serialized = json.dumps(result)
    parsed = json.loads(serialized)
    jsonschema.validate(instance=parsed, schema=schema)


@pytest.mark.integration
def test_end_to_end_live_openwebui(live_llm, chunker, sample_metadata):
    """Run with: pytest -m integration"""
    with open("schemas/json/checklist_schema.json", encoding="utf-8") as sf:
        schema = json.load(sf)

    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    live_orchestrator = IngestionOrchestrator(
        preprocessor=ChecklistPreprocessor(
            live_llm, model_name="mintcastiq-checklist-preprocess"
        ),
        chunker=chunker,
        transformer=ChunkTransformer(
            live_llm, model_name="mintcastiq-checklist-parse"
        ),
    )

    result = live_orchestrator.run(raw, metadata=sample_metadata)
    jsonschema.validate(instance=result, schema=schema)
