from app.services.mineru_service import MinerUService
from app.services.post_processing import PostProcessingService
from app.storage.document_store import DocumentStore
import os

class PDFMinerAgent:
    """
    Agent that orchestrates the execution of MinerU, Post-processing,
    and returns a structured payload.
    """
    def __init__(self):
        self.mineru = MinerUService(output_dir="./data/output")
        self.post_processor = PostProcessingService()
        self.doc_store = DocumentStore()

    def determine_pdf_type(self, md_content: str, rich_media: dict) -> str:
        """
        智能解析管道：根据提取出的结构化特征自动判断 PDF 类型。
        判别依据：公式数量、表格数量、图片数量、文字密度。
        """
        equations = rich_media.get("equations", [])
        tables = rich_media.get("tables", [])
        images = rich_media.get("images", [])

        # 含有大量公式 -> 数学/理论型
        if len(equations) >= 3 or "$$" in md_content or "\\begin{equation}" in md_content:
            return "math_heavy"
        # 含有大量表格 -> 数据/实验型
        if len(tables) >= 3 or "<table" in md_content:
            return "table_heavy"
        # 图片占比高 -> 图文/报告型
        if len(images) >= 5:
            return "figure_rich"
        return "standard_academic"

    def process_pdf(self, pdf_path: str, filename: str | None = None) -> dict:
        """
        End-to-End processing pipeline
        """
        # 1. Parsing via MinerU
        raw_parsed = self.mineru.parse_pdf(pdf_path)

        # 2. Post Processing & Structuring（元数据/章节/富媒体）
        structured_data = self.post_processor.structureData(raw_parsed)

        # 3. PDF type classification（智能解析管道）
        pdf_type = self.determine_pdf_type(
            structured_data.get("content", ""),
            structured_data.get("rich_media", {}),
        )
        structured_data["pdf_type"] = pdf_type

        # 4. 持久化到文档存储，供 RAG / 批量管理使用
        fname = filename or os.path.basename(pdf_path)
        record = self.doc_store.save_document(fname, structured_data)
        structured_data["doc_id"] = record["doc_id"]
        structured_data["filename"] = fname

        return structured_data
