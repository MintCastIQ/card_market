# test_chunker.py
import glob
import pytest


@pytest.mark.parametrize("filename", sorted(glob.glob("pipeline/tests/data/2025_panini_select_baseball.txt")))
def test_chunker_real_files(preprocessor, chunker, filename):
    with open(filename, encoding="utf-8") as source:
        raw = source.read()

    preprocessed = preprocessor.preprocess_raw_text(raw)

    assert preprocessed["metadata"]["year"] is not None

    chunks = chunker.chunk_raw_text(raw)

    assert len(chunks) >= 1
    
