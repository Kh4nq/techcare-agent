from pathlib import Path
from common.contracts import RagChunk, RetrievalHit
from common.errors import FeatureNotImplemented


class LocalRetriever:
    def __init__(self):
        self.chunks: list[RagChunk] = []

    def ingest(self, documents_dir: Path) -> list[RagChunk]:
        raise FeatureNotImplemented("TODO-M03-INGEST")

    def search(self, query: str, *, top_k: int = 3) -> list[RetrievalHit]:
        raise FeatureNotImplemented("TODO-M03-SEARCH")
