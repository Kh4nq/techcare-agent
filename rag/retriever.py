"""M03 local policy retriever: H2 chunking and pure-Python BM25 baseline.

Only policy Markdown files are indexed. Business JSON and references are never read.
Search never calls an embedding model or network API.
"""

import hashlib
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from common.config import ROOT
from common.contracts import ErrorCode, RagChunk, RetrievalHit
from common.errors import TechCareError

BM25_K1 = 1.5
BM25_B = 0.75
MAX_TOP_K = 10
_STEM_RE = re.compile(r"^[a-z_]+$")
_H2_RE = re.compile(r"^## (?!#)\S.*$")
_FENCE_RE = re.compile(r"^(```|~~~)")
_TOKEN_RE = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class _IndexedChunk:
    """Chunk plus the BM25 statistics needed at query time."""

    chunk: RagChunk
    position: int
    term_freq: Counter
    length: int


def _tokenize(text: str) -> list[str]:
    """Split text into lowercase Unicode word tokens after NFC normalization."""
    normalized = unicodedata.normalize("NFC", text).casefold()
    return _TOKEN_RE.findall(normalized)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _source_path(path: Path) -> str:
    """Repo-relative posix path for files inside ROOT; '<dir>/<file>' label otherwise.

    The external-directory label is a pending decision for the leader.
    """
    resolved = path.resolve()
    try:
        return resolved.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return f"{resolved.parent.name}/{resolved.name}"


def _split_h2(text: str, path: Path) -> list[str]:
    """Return H2 sections as text blocks; preamble and H1 are dropped.

    Lines inside fenced code blocks never start a new section.
    """
    sections: list[list[str]] = []
    in_fence = False
    for line in text.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
        elif not in_fence and _H2_RE.match(line):
            sections.append([line])
            continue
        if sections:
            sections[-1].append(line)
    blocks: list[str] = []
    for section in sections:
        block = "\n".join(section).strip()
        if len(section) < 2 or not "\n".join(section[1:]).strip():
            raise TechCareError(ErrorCode.INVALID_INPUT, f"empty H2 section in {path.name}")
        blocks.append(block)
    if not blocks:
        raise TechCareError(ErrorCode.INVALID_INPUT, f"no H2 section in {path.name}")
    return blocks


class LocalRetriever:
    """BM25 retriever over H2 policy chunks. Index is replaced atomically on ingest."""

    def __init__(self):
        self.chunks: list[RagChunk] = []
        self._indexed: list[_IndexedChunk] = []
        self._avgdl: float = 0.0
        self._df: Counter = Counter()

    def ingest(self, documents_dir: Path) -> list[RagChunk]:
        """Build chunks from every top-level *.md file in documents_dir, sorted by name."""
        directory = Path(documents_dir)
        if not directory.is_dir():
            raise TechCareError(ErrorCode.NOT_FOUND, "policy directory is missing")
        files = sorted(p for p in directory.glob("*.md") if p.is_file())
        if not files:
            raise TechCareError(ErrorCode.INVALID_INPUT, "policy directory has no Markdown files")

        chunks: list[RagChunk] = []
        for path in files:
            if not path.resolve().is_relative_to(directory.resolve()):
                raise TechCareError(ErrorCode.FORBIDDEN, "Policy path escapes corpus")
            stem = path.stem
            if not _STEM_RE.match(stem):
                raise TechCareError(ErrorCode.INVALID_INPUT, "document stem must be [a-z_]+")
            try:
                raw = path.read_bytes().decode("utf-8")
            except UnicodeDecodeError as exc:
                raise TechCareError(ErrorCode.INVALID_INPUT, f"{path.name} is not UTF-8") from exc
            normalized = raw.replace("\r\n", "\n")
            source = _source_path(path)
            for index, block in enumerate(_split_h2(normalized, path)):
                chunks.append(
                    RagChunk(
                        chunk_id=f"{stem}#{index}",
                        document_id=stem,
                        text=block,
                        source_path=source,
                        content_sha256=_sha256_text(block),
                        trusted=False,
                    )
                )

        self._build_index(chunks)
        return list(self.chunks)

    def _build_index(self, chunks: list[RagChunk]) -> None:
        indexed: list[_IndexedChunk] = []
        df: Counter = Counter()
        for position, chunk in enumerate(chunks):
            tokens = _tokenize(chunk.text)
            term_freq = Counter(tokens)
            df.update(term_freq.keys())
            indexed.append(_IndexedChunk(chunk, position, term_freq, len(tokens)))
        total_length = sum(item.length for item in indexed)
        # Assign all state at the end so a failed build never leaves a half-updated index.
        self.chunks = list(chunks)
        self._indexed = indexed
        self._df = df
        self._avgdl = total_length / len(indexed) if indexed else 0.0

    def search(self, query: str, *, top_k: int = 3) -> list[RetrievalHit]:
        """Return up to top_k chunks ranked by BM25 score, ties broken by corpus order."""
        if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= MAX_TOP_K:
            raise TechCareError(ErrorCode.INVALID_INPUT, f"top_k must be an int in [1, {MAX_TOP_K}]")
        if not self._indexed:
            raise TechCareError(ErrorCode.INTERNAL, "retriever is not ingested; call ingest first")
        terms = set(_tokenize(query))
        if not terms:
            return []

        n_docs = len(self._indexed)
        scored: list[tuple[float, int, RagChunk]] = []
        for item in self._indexed:
            score = 0.0
            norm = BM25_K1 * (1 - BM25_B + BM25_B * item.length / self._avgdl)
            for term in terms:
                tf = item.term_freq.get(term, 0)
                if tf == 0:
                    continue
                df = self._df[term]
                idf = math.log1p((n_docs - df + 0.5) / (df + 0.5))
                score += idf * tf * (BM25_K1 + 1) / (tf + norm)
            if score > 0.0:
                scored.append((score, item.position, item.chunk))

        scored.sort(key=lambda row: (-row[0], row[1]))
        return [RetrievalHit(chunk=chunk, score=score) for score, _, chunk in scored[:top_k]]
