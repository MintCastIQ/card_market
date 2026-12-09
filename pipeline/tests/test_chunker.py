import glob
import pytest


@pytest.mark.parametrize(
    "filename",
    sorted(glob.glob("pipeline/tests/data/*.txt")),
)
def test_chunker_respects_token_limit_and_line_boundaries(chunker, filename):
    with open(filename, encoding="utf-8") as source:
        raw = source.read()

    chunks = chunker.chunk_raw_text(raw)

    assert len(chunks) >= 1
    for chunk in chunks:
        assert isinstance(chunk, str)
        assert len(chunk.strip()) > 0
        assert chunker.count_tokens(chunk) <= chunker.max_tokens

    rejoined_lines = "\n".join(chunks).splitlines()
    expected_lines = [line for line in raw.splitlines() if line.strip()]
    assert rejoined_lines == expected_lines

