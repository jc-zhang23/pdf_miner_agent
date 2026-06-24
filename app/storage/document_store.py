"""
文档存储服务：负责将 Agent 解析出的结构化文档持久化，
供 RAG 检索和批量管理使用。采用 JSON 文件做轻量存储（零依赖，方便演示）。
"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class DocumentStore:
    def __init__(self, store_dir: str = "./data/document_store"):
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        # 索引文件：记录所有文档的元数据
        self.index_file = self.store_dir / "index.json"
        if not self.index_file.exists():
            self._save_index({})

    # ------------------------------------------------------------------ #
    #  内部工具
    # ------------------------------------------------------------------ #
    def _load_index(self) -> dict:
        with open(self.index_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_index(self, index: dict):
        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------ #
    #  对外接口
    # ------------------------------------------------------------------ #
    def save_document(self, filename: str, structured_data: dict) -> dict:
        """
        将一份解析好的文档写入存储，返回包含 doc_id 的记录。
        """
        doc_id = uuid.uuid4().hex[:12]
        record = {
            "doc_id": doc_id,
            "filename": filename,
            "pdf_type": structured_data.get("pdf_type", "unknown"),
            "metadata": structured_data.get("metadata", {}),
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }

        # 把完整结构化内容（含 markdown 正文）单独存一份
        content_file = self.store_dir / f"{doc_id}.json"
        with open(content_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "doc_id": doc_id,
                    "filename": filename,
                    **structured_data,
                },
                f,
                ensure_ascii=False,
                indent=2,
            )

        # 更新索引
        index = self._load_index()
        index[doc_id] = record
        self._save_index(index)
        return record

    def get_document(self, doc_id: str) -> dict | None:
        """根据 doc_id 读取完整文档内容"""
        content_file = self.store_dir / f"{doc_id}.json"
        if not content_file.exists():
            return None
        with open(content_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_documents(self) -> list[dict]:
        """列出所有已存储文档的摘要信息"""
        index = self._load_index()
        return list(index.values())

    def get_all_contents(self) -> list[dict]:
        """
        加载所有文档的完整内容（供 RAG 检索使用）。
        """
        index = self._load_index()
        docs = []
        for doc_id in index:
            doc = self.get_document(doc_id)
            if doc:
                docs.append(doc)
        return docs

    def delete_document(self, doc_id: str) -> bool:
        """删除指定文档"""
        index = self._load_index()
        if doc_id not in index:
            return False
        content_file = self.store_dir / f"{doc_id}.json"
        if content_file.exists():
            content_file.unlink()
        del index[doc_id]
        self._save_index(index)
        return True
