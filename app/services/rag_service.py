"""
科研问答增强（RAG）服务
================================================
轻量级实现，零外部依赖（不强制要求向量数据库）。
流程：
  1. 将已存储文档的 Markdown 正文按段落切分为 chunk
  2. 对每个 chunk 构建 TF-IDF 特征（纯 Python）
  3. 用户提问时，对 query 做同样向量化，计算余弦相似度召回 Top-K
  4. 拼接检索到的上下文，返回给调用方（平台可再接 LLM 生成答案）
"""
import math
import re
from collections import Counter
from typing import NamedTuple

from app.storage.document_store import DocumentStore


class RetrievalResult(NamedTuple):
    doc_id: str
    filename: str
    paragraph: str
    score: float


# ----------------------------------------------------------- #
#  TF-IDF 工具
# ----------------------------------------------------------- #
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    """简易分词：对中英文混合文本都能工作的 token 切分"""
    return [t.lower() for t in _TOKEN_RE.findall(text)]


def _compute_tfidf(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    tf = Counter(tokens)
    total = sum(tf.values()) or 1
    return {term: (cnt / total) * idf.get(term, 0.0) for term, cnt in tf.items()}


def _cosine(v1: dict[str, float], v2: dict[str, float]) -> float:
    if not v1 or not v2:
        return 0.0
    dot = sum(v1.get(t, 0.0) * v2.get(t, 0.0) for t in v1 if t in v2)
    n1 = math.sqrt(sum(x * x for x in v1.values()))
    n2 = math.sqrt(sum(x * x for x in v2.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0


# ----------------------------------------------------------- #
#  RAG 服务
# ----------------------------------------------------------- #
class RAGService:
    def __init__(self, doc_store: DocumentStore | None = None):
        self.doc_store = doc_store or DocumentStore()
        self.chunks: list[dict] = []          # [{doc_id, filename, text}]
        self.idf: dict[str, float] = {}
        self.chunk_vectors: list[dict[str, float]] = []
        self._indexed = False

    # ------------------------- 索引构建 ------------------------- #
    def build_index(self):
        """加载所有已存储文档，切分段落，构建 TF-IDF 索引"""
        self.chunks = []
        docs = self.doc_store.get_all_contents()
        df: Counter = Counter()

        for doc in docs:
            content = doc.get("content", "")
            for para in self._split_paragraphs(content):
                tokens = _tokenize(para)
                if len(tokens) < 3:
                    continue
                self.chunks.append({
                    "doc_id": doc.get("doc_id", ""),
                    "filename": doc.get("filename", ""),
                    "text": para,
                })
                for term in set(tokens):
                    df[term] += 1

        # 计算 IDF
        N = len(self.chunks) or 1
        self.idf = {term: math.log((1 + N) / (1 + cnt)) + 1.0
                    for term, cnt in df.items()}

        # 预计算每个 chunk 的向量
        self.chunk_vectors = [
            _compute_tfidf(_tokenize(c["text"]), self.idf) for c in self.chunks
        ]
        self._indexed = True
        return len(self.chunks)

    @staticmethod
    def _split_paragraphs(text: str) -> list[str]:
        """按空行 / Markdown 标题切分为段落 chunk"""
        parts = re.split(r"\n\s*\n", text)
        # 进一步把超长段落按句子拆分，保证检索粒度
        chunks = []
        for p in parts:
            p = p.strip()
            if len(p) > 500:
                sentences = re.split(r"(?<=[。！？.!?\n])", p)
                buf = ""
                for s in sentences:
                    buf += s
                    if len(buf) >= 300:
                        chunks.append(buf.strip())
                        buf = ""
                if buf.strip():
                    chunks.append(buf.strip())
            elif p:
                chunks.append(p)
        return chunks

    # ------------------------- 检索 ------------------------- #
    def retrieve(self, query: str, top_k: int = 3) -> list[RetrievalResult]:
        """对 query 进行检索，返回 Top-K 相关段落"""
        if not self._indexed:
            self.build_index()
        if not self.chunks:
            return []

        q_vec = _compute_tfidf(_tokenize(query), self.idf)
        scored = []
        for chunk, vec in zip(self.chunks, self.chunk_vectors):
            sim = _cosine(q_vec, vec)
            scored.append((sim, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for sim, chunk in scored[:top_k]:
            results.append(RetrievalResult(
                doc_id=chunk["doc_id"],
                filename=chunk["filename"],
                paragraph=chunk["text"],
                score=round(sim, 4),
            ))
        return results

    def build_context(self, query: str, top_k: int = 3) -> str:
        """拼接检索结果为一段可直接喂给 LLM 的上下文"""
        results = self.retrieve(query, top_k)
        if not results:
            return "（未检索到相关文献内容）"
        ctx_parts = []
        for i, r in enumerate(results, 1):
            ctx_parts.append(
                f"[文献{i}] {r.filename} (相关度={r.score})\n{r.paragraph}"
            )
        return "\n\n---\n\n".join(ctx_parts)

    def ask(self, query: str, doc_id: str | None = None, top_k: int = 3) -> dict:
        """
        科研问答增强接口。
        若指定 doc_id，则只在该文档范围内检索；否则全局检索。
        返回检索到的上下文和命中段落。
        平台/上层应用可拿 context 再调用 LLM 生成最终答案。
        """
        results = self.retrieve(query, top_k)
        if doc_id:
            results = [r for r in results if r.doc_id == doc_id]

        return {
            "query": query,
            "doc_id": doc_id,
            "num_hits": len(results),
            "context": "\n\n---\n\n".join(
                f"[{r.filename} | score={r.score}]\n{r.paragraph}" for r in results
            ),
            "sources": [
                {"doc_id": r.doc_id, "filename": r.filename,
                 "score": r.score, "snippet": r.paragraph[:200]}
                for r in results
            ],
        }
