# conftest.py
import pytest
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.transformer import ChunkTransformer
from pipeline.universe.orchestrator import IngestionOrchestrator


@pytest.fixture(scope="session")
def llm():
    """
    Real LM Studio client hitting your workstation.
    """
    return LLMClient(
        base_url="http://192.168.1.70:1234/v1",
        default_model="qwen2.5-14b-instruct-q4_k_m",
    )


@pytest.fixture(scope="session")
def preprocessor(llm):
    return ChecklistPreprocessor(llm)


@pytest.fixture(scope="session")
def chunker():
    return ChecklistChunker()


@pytest.fixture(scope="session")
def transformer(llm):
    return ChunkTransformer(llm)


@pytest.fixture(scope="session")
def orchestrator(preprocessor, chunker, transformer):
    return IngestionOrchestrator(preprocessor, chunker, transformer)
