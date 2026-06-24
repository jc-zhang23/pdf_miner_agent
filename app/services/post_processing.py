import re

class PostProcessingService:
    # DOI 匹配：标准 DOI 形如 10.xxxx/xxxx
    _DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", re.UNICODE)
    # 用于丢弃明显不是作者名的行（含机构/邮箱/数字/章节号等）
    _NON_AUTHOR_RE = re.compile(
        r"[@\d]|university|institute|lab|corporat|technolog|department|"
        r"college|school|center|centre|http|www\.|all rights reserved",
        re.IGNORECASE,
    )

    @staticmethod
    def clean_text(text: str) -> str:
        """
        Basic cleaning and denoising of extracted text.
        """
        # Remove consecutive empty lines
        text = re.sub(r'\n\s*\n', '\n\n', text)
        # Fix broken words spanning lines (hyphenation at EOL)
        text = re.sub(r'(\w+)-\n(\w+)', r'\1\2\n', text)
        return text
        
    @staticmethod
    def extract_metadata(md_content: str, json_content: dict) -> dict:
        """
        抽取元数据：标题(Title)、作者(Authors)、DOI。
        - Title：优先 content_list 第一条 text 块，回退 Markdown 首个标题。
        - Authors：标题之后、首个章节/Abstract 之前的 text 块，按行解析姓名
                  （剔除机构、邮箱、数字等非作者行）。
        - DOI：在正文与 content_list 中扫描标准 DOI 正则（10.xxxx/xxx）。
        """
        metadata = {}
        text_blocks = []
        # 尝试从 content_list 第一条 text 块提取标题
        if isinstance(json_content, list):
            for block in json_content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text = block.get("text", "").strip()
                    if text:
                        metadata["Title"] = text.split("\n")[0][:200]
                        break
        # 回退：Markdown 首个标题
        if "Title" not in metadata:
            match = re.search(r'^#\s+(.+)', md_content, re.MULTILINE)
            if match:
                metadata["Title"] = match.group(1).strip()
        # 收集标题之后、首个章节标题之前的 text 块（用于解析作者）
        if isinstance(json_content, list):
            seen_title = "Title" in metadata
            for block in json_content:
                if not isinstance(block, dict) or block.get("type") != "text":
                    continue
                level = block.get("text_level", block.get("level", 0))
                text = block.get("text", "").strip()
                # 跳过标题块本身
                if seen_title and text.split("\n")[0][:200] == metadata["Title"]:
                    continue
                # 遇到章节标题（text_level>0，如 Abstract/Introduction）即停止
                if level and int(level) > 0:
                    break
                text_blocks.append(text)
        # 解析作者：按行切分，过滤机构/邮箱/数字行，取看似人名的短行
        authors = []
        for tb in text_blocks:
            for line in tb.split("\n"):
                line = line.strip().strip(",;").strip()
                if not line or len(line) > 80:
                    continue
                if PostProcessingService._NON_AUTHOR_RE.search(line):
                    continue
                # 人名通常含 1-4 个单词、首字母大写；剔除整句
                words = line.split()
                if 1 <= len(words) <= 5 and line not in authors:
                    authors.append(line)
        if authors:
            metadata["Authors"] = ", ".join(authors[:10])
        # 提取 DOI：扫描全部 content_list 文本块与 Markdown 正文（DOI 常出现在摘要/参考文献）
        all_text = [md_content]
        if isinstance(json_content, list):
            for block in json_content:
                if isinstance(block, dict) and block.get("type") == "text":
                    all_text.append(block.get("text", ""))
        for tb in all_text:
            m = PostProcessingService._DOI_RE.search(tb)
            if m:
                metadata["DOI"] = m.group(1).rstrip(".,;)")
                break
        return metadata

    @staticmethod
    def extract_chapters_and_media(json_content: dict) -> dict:
        """
        从 MinerU 的 content_list.json 中抽取章节大纲与富媒体清单。
        返回 {"chapters": [...], "images": [...], "tables": [...], "equations": [...]}
        """
        chapters: list[dict] = []
        images: list[dict] = []
        tables: list[dict] = []
        equations: list[dict] = []

        if not isinstance(json_content, list):
            return {"chapters": chapters, "images": images,
                    "tables": tables, "equations": equations}

        for idx, block in enumerate(json_content):
            if not isinstance(block, dict):
                continue
            btype = block.get("type", "")
            level = block.get("text_level", block.get("level", 0))

            # 章节标题
            if btype == "text" and level and int(level) > 0:
                chapters.append({
                    "level": int(level),
                    "title": block.get("text", "").strip(),
                    "block_index": idx,
                })
            # 富媒体：图片
            elif btype == "image":
                images.append({
                    "path": block.get("img_path", block.get("page_idx", "")),
                    "caption": block.get("img_caption", block.get("text", "")),
                    "block_index": idx,
                })
            # 富媒体：表格
            elif btype == "table":
                tables.append({
                    "html_or_markdown": block.get("text", block.get("table_body", "")),
                    "caption": block.get("table_caption", ""),
                    "block_index": idx,
                })
            # 富媒体：公式
            elif btype == "equation":
                equations.append({
                    "latex": block.get("text", ""),
                    "block_index": idx,
                })
        return {
            "chapters": chapters,
            "images": images,
            "tables": tables,
            "equations": equations,
        }

    @staticmethod
    def structureData(raw_data: dict) -> dict:
        """
        Transforms MinerU raw output into the structured output required by the assignment:
        Metadata, Chapters, Rich Media
        """
        cleaned_md = PostProcessingService.clean_text(raw_data.get("markdown", ""))
        json_content = raw_data.get("structured_json", {})
        metadata = PostProcessingService.extract_metadata(cleaned_md, json_content)
        rich = PostProcessingService.extract_chapters_and_media(json_content)

        return {
            "metadata": metadata,
            "content": cleaned_md,
            "chapters": rich["chapters"],
            "rich_media": {
                "images": rich["images"],
                "tables": rich["tables"],
                "equations": rich["equations"],
            },
            "raw_json": json_content,
        }
