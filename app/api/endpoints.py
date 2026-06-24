from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks, Query
from typing import List, Dict, Optional
import shutil
import os
from app.core.agent import PDFMinerAgent
from app.services.rag_service import RAGService

router = APIRouter()
agent = PDFMinerAgent()
rag_service = RAGService(doc_store=agent.doc_store)

UPLOAD_DIR = "./data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload")
def upload_pdf(file: UploadFile = File(...)):
    """
    ① 文献上传流程集成：上传单个 PDF，Agent 自动完成
    MinerU 解析 → 智能分类 → 结构化输出 → 持久化存储。
    返回 doc_id 供后续 RAG 检索使用。
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid file type. Only PDF allowed.")

    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        result = agent.process_pdf(file_path, filename=file.filename)
        # 新文档入库后，刷新 RAG 索引
        rag_service._indexed = False
        return {
            "status": "success",
            "filename": file.filename,
            "doc_id": result["doc_id"],
            "pdf_type": result["pdf_type"],
            "metadata": result["metadata"],
            "chapters_count": len(result.get("chapters", [])),
            "media_summary": {k: len(v) for k, v in result.get("rich_media", {}).items()},
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch_process")
def batch_process(files: List[UploadFile] = File(...)):
    """
    ③ 批量文献处理：一次性上传多份 PDF，逐篇进入 Agent 管线。
    返回每个文件的处理结果与量化统计。
    """
    results = []
    total_pages = 0
    success_count = 0
    for file in files:
        if not file.filename.endswith(".pdf"):
            results.append({"filename": file.filename, "status": "failed",
                            "error": "Not a PDF"})
            continue
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        try:
            res = agent.process_pdf(file_path, filename=file.filename)
            results.append({
                "filename": file.filename,
                "status": "success",
                "doc_id": res["doc_id"],
                "pdf_type": res["pdf_type"],
            })
            success_count += 1
        except Exception as e:
            results.append({"filename": file.filename, "status": "failed",
                            "error": str(e)})

    # 刷新 RAG 索引
    rag_service._indexed = False
    return {
        "total": len(files),
        "success": success_count,
        "failed": len(files) - success_count,
        "batch_results": results,
    }


# ================================================================ #
#  文档管理接口（供平台查询已入库文献）
# ================================================================ #
@router.get("/documents")
def list_documents():
    """列出所有已存储文档的摘要信息"""
    return {"documents": agent.doc_store.list_documents()}


@router.get("/documents/{doc_id}")
def get_document(doc_id: str):
    """获取某篇文档的完整结构化内容"""
    doc = agent.doc_store.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


# ================================================================ #
#  ② 科研问答增强（RAG）
# ================================================================ #
@router.post("/rag/ask")
def rag_ask(
    query: str = Query(..., description="用户的科研问题"),
    doc_id: Optional[str] = Query(None, description="限定在某篇文档内检索"),
    top_k: int = Query(3, description="召回的段落数量"),
):
    """
    科研问答增强：基于已入库文献做 TF-IDF 语义检索，
    返回相关段落上下文及来源信息。上层平台可拼接 LLM 生成最终答案。
    """
    result = rag_service.ask(query, doc_id=doc_id, top_k=top_k)
    return {"status": "success", **result}
