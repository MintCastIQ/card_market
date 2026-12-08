# /srv/card-market/pipeline/2_universe/chunker.py
import tiktoken

class ChecklistChunker:
    def __init__(self, max_tokens: int = 1500):
        # Use a tokenizer compatible with your model
        self.enc = tiktoken.get_encoding("cl100k_base")
        self.max_tokens = max_tokens

    def count_tokens(self, text: str) -> int:
        return len(self.enc.encode(text))

    def chunk_raw_text(self, raw: str) -> list[str]:
        """
        Chunk raw checklist text into safe, line-based chunks.
        Ensures no chunk exceeds max_tokens.
        """
        lines = raw.splitlines()
        chunks = []
        current_chunk = []

        for line in lines:
            candidate = "\n".join(current_chunk + [line])
            if self.count_tokens(candidate) > self.max_tokens:
                # finalize current chunk
                if current_chunk:
                    chunks.append("\n".join(current_chunk))
                # start new chunk
                current_chunk = [line]
            else:
                current_chunk.append(line)

        # add final chunk
        if current_chunk:
            chunks.append("\n".join(current_chunk))

        return chunks
