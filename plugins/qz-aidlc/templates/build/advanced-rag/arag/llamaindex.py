"""LlamaIndex as an alternative ingest and retrieval path: `[answer] strategy = "llamaindex"` (or `--strategy llamaindex`).

The kit's own parsers still read the documents (every format, OCR, the masks at ingest, the manifest's access and
scope), so nothing a person may not read and nothing masked ever reaches LlamaIndex. From the parsed sections on,
LlamaIndex does the work: its SentenceSplitter makes the nodes, its VectorStoreIndex keeps their vectors
(`.arag/llamaindex/`, rebuilt when the kit's index changes), and its retrievers find the candidates, with access
control inside the query: a metadata filter on the groups that may read each document, on the document's status and
on scope. With `[llamaindex] fuse_bm25 = true` its QueryFusionRetriever fuses the vectors with BM25 over the kit's
FTS5 index (access control in the SQL), by reciprocal rank. The kit's reranker, answer, refusal, checks and trace
follow unchanged, so the two paths are measured on the same golden questions: `uv run -m arag compare --with llamaindex`.

Optional: `uv sync --extra llamaindex`. Nothing here calls a model or the network: the embedder is the kit's own (the
same model as hybrid), the fusion retriever writes no extra queries (num_queries=1) and its model slot holds
LlamaIndex's MockLLM, and LlamaIndex's tokenizer files ship inside its package."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from . import embed, rerank
from . import search as S
from .hybrid import _hit, _withheld

_INDEX: dict[str, object] = {}


def available() -> bool:
    try:
        import llama_index.core  # noqa: F401
    except ImportError:
        return False
    return True


def _need() -> None:
    if not available():
        raise SystemExit("The llamaindex strategy needs LlamaIndex: uv sync --extra llamaindex")


def _settings(cfg) -> dict:
    s = cfg.data.get("llamaindex") or {}
    return {"chunk_size": int(s.get("chunk_size", 512)), "chunk_overlap": int(s.get("chunk_overlap", 64)),
            "fuse_bm25": bool(s.get("fuse_bm25", True)), "path": str(s.get("path", ".arag/llamaindex"))}


def _embedding(embedder):
    """The kit's embedder in LlamaIndex's shape, so both paths embed with the same model."""
    from llama_index.core.base.embeddings.base import BaseEmbedding
    from pydantic import PrivateAttr

    class KitEmbedding(BaseEmbedding):
        _e: object = PrivateAttr()

        def __init__(self, e):
            super().__init__(model_name=e.name, embed_batch_size=64)
            self._e = e

        def _get_query_embedding(self, query: str) -> list[float]:
            return self._e.query(query).tolist()

        async def _aget_query_embedding(self, query: str) -> list[float]:
            return self._get_query_embedding(query)

        def _get_text_embedding(self, text: str) -> list[float]:
            return self._e.passages([text])[0].tolist()

        def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
            return self._e.passages(texts).tolist()

    return KitEmbedding(embedder)


def _sections(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute("""SELECT n.rowid, n.doc_id, n.search_path, n.text, d.status,
                                 (SELECT group_concat(grp, ',') FROM doc_acl a WHERE a.doc_id = n.doc_id) AS readers
                          FROM nodes n JOIN docs d ON d.doc_id = n.doc_id ORDER BY n.rowid""").fetchall()


def fingerprint(con: sqlite3.Connection, cfg, embedder) -> str:
    """What the LlamaIndex index was built from: the kit's sections and who may read them, the embedder, the splitter."""
    h = hashlib.sha256(json.dumps({k: v for k, v in _settings(cfg).items() if k != "fuse_bm25"} | {"embedder": embedder.name}, sort_keys=True).encode())
    for r in _sections(con):
        h.update(f"{r['rowid']}\x1f{r['search_path']}\x1f{r['status']}\x1f{r['readers']}\x1f{r['text']}\x1e".encode("utf-8"))
    return h.hexdigest()


def build(con: sqlite3.Connection, cfg, embedder=None):
    """Splits the kit's sections into LlamaIndex nodes, embeds them and persists the index beside the kit's."""
    _need()
    from llama_index.core import Document, StorageContext, VectorStoreIndex
    from llama_index.core.node_parser import SentenceSplitter
    embedder = embedder or embed.get(cfg)
    st, dest = _settings(cfg), cfg.root / _settings(cfg)["path"]
    docs = []
    for r in _sections(con):
        meta = {"rowid": r["rowid"], "document": r["doc_id"], "section": r["search_path"], "status": r["status"] or "",
                "readers": sorted((r["readers"] or "").split(",")) if r["readers"] else []}
        docs.append(Document(text=r["text"] or "", metadata=meta, id_=f"s{r['rowid']}",
                             excluded_embed_metadata_keys=["rowid", "document", "status", "readers"],
                             excluded_llm_metadata_keys=["rowid", "document", "status", "readers"]))
    nodes = SentenceSplitter(chunk_size=st["chunk_size"], chunk_overlap=st["chunk_overlap"]).get_nodes_from_documents(docs)
    index = VectorStoreIndex(nodes, embed_model=_embedding(embedder), storage_context=StorageContext.from_defaults(), show_progress=False)
    dest.mkdir(parents=True, exist_ok=True)
    index.storage_context.persist(persist_dir=str(dest))
    (dest / "built.json").write_text(json.dumps({"fingerprint": fingerprint(con, cfg, embedder), "nodes": len(nodes),
                                                 "sections": len(docs), "embedder": embedder.name}, indent=1), encoding="utf-8")
    _INDEX[str(dest)] = (fingerprint(con, cfg, embedder), index)
    return index


def load(con: sqlite3.Connection, cfg, embedder=None):
    """The persisted index when it was built from what the kit holds now; otherwise built again."""
    _need()
    from llama_index.core import StorageContext, load_index_from_storage
    embedder = embedder or embed.get(cfg)
    dest = cfg.root / _settings(cfg)["path"]
    fp = fingerprint(con, cfg, embedder)
    held = _INDEX.get(str(dest))
    if held and held[0] == fp:
        return held[1]
    try:
        built = json.loads((dest / "built.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        built = {}
    if built.get("fingerprint") != fp:
        return build(con, cfg, embedder)
    index = load_index_from_storage(StorageContext.from_defaults(persist_dir=str(dest)), embed_model=_embedding(embedder))
    _INDEX[str(dest)] = (fp, index)
    return index


def _bm25_retriever(con: sqlite3.Connection, cfg, groups: list[str], cs: list[S.Concept], fetch: int):
    """BM25 over the kit's FTS5 index as a LlamaIndex retriever; the kit's SQL keeps out what this person may not read."""
    from llama_index.core.retrievers import BaseRetriever
    from llama_index.core.schema import NodeWithScore, TextNode

    class KitBM25(BaseRetriever):
        def _retrieve(self, query_bundle):
            hits = S.search(con, cfg, query_bundle.query_str, groups, k=fetch, cs=cs)
            return [NodeWithScore(node=TextNode(text=h.text, id_=f"bm25-{h.rowid}", metadata={"rowid": h.rowid}), score=float(h.score))
                    for h in hits]

    return KitBM25()


def search(con: sqlite3.Connection, cfg, question: str, groups: list[str], cs: list[S.Concept], trace=None,
           stats: dict | None = None) -> list[S.Hit]:
    """The LlamaIndex candidates as the kit's sections (a section is as good as its best node), deduplicated,
    reranked and cut to k, like hybrid.search."""
    from llama_index.core.llms import MockLLM
    from llama_index.core.retrievers import QueryFusionRetriever
    from llama_index.core.vector_stores import FilterCondition, FilterOperator, MetadataFilter, MetadataFilters
    from .index import out_of_scope
    k, fetch = int(cfg["search"]["k"]), int(cfg["hybrid"]["fetch_k"])
    if not groups:
        return []
    rules = [MetadataFilter(key="readers", value=list(groups), operator=FilterOperator.ANY)]
    if not cfg["search"]["include_superseded"]:
        rules.append(MetadataFilter(key="status", value="current", operator=FilterOperator.EQ))
    skip = sorted(out_of_scope(con, groups, question))
    if skip:
        rules.append(MetadataFilter(key="document", value=skip, operator=FilterOperator.NIN))   # LlamaIndex keeps doc_id for its own
    index = load(con, cfg)
    retriever = index.as_retriever(similarity_top_k=fetch, filters=MetadataFilters(filters=rules, condition=FilterCondition.AND))
    if _settings(cfg)["fuse_bm25"] and cs:
        retriever = QueryFusionRetriever([retriever, _bm25_retriever(con, cfg, groups, cs, fetch)], llm=MockLLM(), mode="reciprocal_rerank",
                                         similarity_top_k=fetch, num_queries=1, use_async=False)
    best: dict[int, float] = {}
    for n in retriever.retrieve(question):
        rowid = int(n.node.metadata["rowid"])
        best[rowid] = max(best.get(rowid, float("-inf")), float(n.score or 0.0))
    ranked = sorted(best.items(), key=lambda x: -x[1])[:fetch]
    hits, dupes = S.dedupe([_hit(con, rowid, round(s, 5), cs) for rowid, s in ranked])
    if stats is not None:
        stats["near_duplicates"] = dupes
    rr = rerank.get(cfg)
    if rr is not None and hits:
        for h, s in zip(hits, rr.score(question, [f"{h.doc_title} > {h.section}\n{h.text}" for h in hits])):
            h.rerank = s
        hits.sort(key=lambda h: -h.rerank)
    hits = hits[:k]
    if trace is not None:
        held = _withheld(con, cfg, cs, groups, fetch)
        trace.add("policy", determination="filtered" if held else "allowed", filtered_sections=held)
        trace.add("exploration", llamaindex=[{"section": f"{h.doc_title} > {h.section}", "score": h.score} for h in hits],
                  fused_with_bm25=_settings(cfg)["fuse_bm25"])
        trace.add("focus", reranker=rr.name if rr else "none", kept=[{"section": f"{h.doc_title} > {h.section}", "score": getattr(h, "rerank", h.score)} for h in hits])
    return hits
