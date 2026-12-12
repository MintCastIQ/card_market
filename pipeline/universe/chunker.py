import tiktoken
from pipeline.config import CONFIG


class ChecklistChunker:
    """
    Splits raw or normalized checklist text into token-safe chunks along
    line boundaries so no chunk exceeds `max_tokens`.
    """
    
    def __init__(self, max_tokens: int = CONFIG.chunk_max_tokens) -> None:

        self.enc = tiktoken.get_encoding("cl100k_base")
        self.max_tokens = max_tokens

    def count_tokens(self, text: str) -> int:
        return len(self.enc.encode(text))

    def _split_oversized_line(self, line: str) -> list[str]:
        """Split a single line exceeding `max_tokens` on word boundaries."""
        words = line.split(" ")
        parts: list[str] = []
        current: list[str] = []

        for word in words:
            candidate = " ".join(current + [word])
            if self.count_tokens(candidate) > self.max_tokens and current:
                parts.append(" ".join(current))
                current = [word]
            else:
                current.append(word)

        if current:
            parts.append(" ".join(current))
        return parts

    def chunk_raw_text(self, raw: str) -> list[str]:
        """
        Chunk checklist text into non-empty, line-aligned strings where every
        chunk has <= `max_tokens`.
        """
        lines = [line for line in raw.splitlines() if line.strip()]
        chunks: list[str] = []
        current_chunk: list[str] = []

        for line in lines:
            sublines = (
                self._split_oversized_line(line)
                if self.count_tokens(line) > self.max_tokens
                else [line]
            )
            for subline in sublines:
                candidate = "\n".join(current_chunk + [subline])
                if self.count_tokens(candidate) > self.max_tokens and current_chunk:
                    chunks.append("\n".join(current_chunk))
                    current_chunk = [subline]
                else:
                    current_chunk.append(subline)

        if current_chunk:
            chunks.append("\n".join(current_chunk))

        return chunks
