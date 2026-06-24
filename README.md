# PDF-Miner Agent

> 面向学术文献的多模态 PDF 智能解析与检索 Agent，基于 [MinerU]解析引擎与轻量级 TF-IDF RAG，零向量库依赖，开箱即用。

本项目是一个 FastAPI 服务，能够自动解析科研 PDF 文档，提取元数据、章节大纲、图片 / 表格 / 公式等富媒体，对文档进行智能类型分类，并提供基于 TF-IDF 的语义检索（RAG）能力，为上层科研问答平台提供结构化数据与上下文召回。

## 核心特性

- **多模态深度解析**：通过 MinerU（doclayout_yolo / UniMERNet / TableMaster 等模型）解析 PDF，输出 Markdown 正文与结构化 `content_list.json`，精确提取图片、表格与 LaTeX 公式。
- **智能类型分类**：根据公式 / 表格 / 图片数量与文本特征，自动判定 PDF 类型（数学理论型、数据实验型、图文报告型、标准学术型），辅助下游差异化处理。
- **轻量级 RAG**：纯 Python 实现 TF-IDF + 余弦相似度检索，无需向量数据库即可完成段落级语义召回，返回可直接拼接给 LLM 的上下文。
- **结构化存储**：JSON 文件存储，零依赖、易部署，每篇文档生成独立 `doc_id` 并维护索引。
- **RESTful API**：5 个接口覆盖单篇上传、批量处理、文档管理、科研问答，内置 CORS 与 Swagger 自动文档，便于平台集成。
- **量化对比**：内置与 PyPDF2 纯文本基线的端到端对比，量化结构化抽取能力的提升。

## 系统架构

```
                        ┌──────────────────────────────────────────┐
                        │              FastAPI Server              │
                        │            (app/main.py, :8000)          │
                        └──────────────────┬───────────────────────┘
                                           │
                 ┌─────────────────────────┼─────────────────────────┐
                 │                         │                          │
         POST /upload            POST /batch_process          POST /rag/ask
        GET /documents          GET /documents/{doc_id}
                 │                         │                          │
                 └────────────┬────────────┘                          │
                              ▼                                       │
                   ┌───────────────────────┐                          │
                   │   PDFMinerAgent       │   (app/core/agent.py)    │
                   │   编排执行管道         │                          │
                   └──────────┬────────────┘                          │
           ┌──────────────────┼───────────────────┐                   │
           ▼                  ▼                   ▼                   │
  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐         │
  │  MinerUService  │ │PostProcessing   │ │ DocumentStore   │◀────────┘
  │ (magic-pdf CLI) │ │ (元数据/章节/   │ │ (JSON 持久化)   │
  │  多模态解析      │ │  富媒体提取)    │ │                 │
  └────────┬────────┘ └────────┬────────┘ └────────┬────────┘
           │                   │                   │
           ▼                   ▼                   ▼
      data/output/        结构化数据          data/document_store/
      (Markdown+JSON)                          (index.json + doc.json)
                                                   │
                                                   ▼
                                           ┌─────────────────┐
                                           │   RAGService     │  (app/services/rag_service.py)
                                           │ TF-IDF + 余弦相似 │
                                           │ 段落级语义检索    │
                                           └─────────────────┘
```

## 处理管道

`PDFMinerAgent.process_pdf()` 串联以下四个阶段：

1. **MinerU 解析**：调用 `mineru -p <pdf> -o <output>` 多模态解析，读取 Markdown 与 `*_content_list.json`。
2. **后处理结构化**：清洗文本、提取元数据（标题）、抽取章节大纲与富媒体清单（图片 / 表格 / 公式）。
3. **智能分类**：依据公式、表格、图片数量与文本特征判定 PDF 类型。
4. **持久化**：写入文档存储并返回 `doc_id`，同时标记 RAG 索引失效，下次检索自动重建。

## 目录结构

```
pdf_miner_agent/
├── app/
│   ├── main.py                      # FastAPI 应用入口 (CORS + 路由挂载)
│   ├── api/
│   │   └── endpoints.py             # 5 个 RESTful 接口定义
│   ├── core/
│   │   └── agent.py                 # PDFMinerAgent 编排逻辑 + 类型分类
│   ├── services/
│   │   ├── mineru_service.py        # MinerU (magic-pdf) 解析封装
│   │   ├── post_processing.py       # 文本清洗 / 元数据 / 章节 / 富媒体提取
│   │   └── rag_service.py           # TF-IDF 语义检索 (RAG)
│   └── storage/
│       └── document_store.py        # JSON 文档存储
├── tests/
│   ├── test_agent_api.py            # API 接口功能测试
│   ├── test_e2e.py                  # 端到端集成测试 + 量化对比
│   └── test_mineru_capabilities.sh  # MinerU 5 类 PDF 部署验证脚本
├── data/                            # 运行时数据 (uploads / output / document_store)
├── requirements.txt
└── README.md
```

## 技术栈

| 层级 | 技术 |
|------|------|
| Web 框架 | FastAPI + Uvicorn |
| PDF 解析 | MinerU（magic-pdf） / PDF-Extract-Kit |
| 检索引擎 | 纯 Python TF-IDF + 余弦相似度（无外部向量库） |
| 存储 | JSON 文件（轻量、零依赖） |
| 测试 | requests + PyPDF2（基线对比） |

## 快速开始

### 环境要求

- Python 3.10+
- MinerU（含 `mineru` / `magic-pdf` CLI），需在独立环境中按其官方文档部署
- 运行时所需的 `mineru` 命令必须在当前 PATH 中可用

### 1. 克隆仓库

```bash
git clone
cd pdf_miner_agent
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

> MinerU 不通过 pip 安装。请按 [MinerU 官方文档](https://github.com/opendatalab/MinerU) 在独立 conda 环境中部署 PDF-Extract-Kit 及相关模型（doclayout_yolo / UniMERNet / TableMaster）。确保 `mineru` 命令可在执行服务的环境中调用。

### 3. 启动服务

```bash
python -m app.main
```

服务默认运行在 `http://0.0.0.0:8000`。启动后访问：

- Swagger 文档：`http://localhost:8000/docs`
- ReDoc 文档：`http://localhost:8000/redoc`

## API 接口

所有接口挂载在 `/api/v1` 前缀下。

### ① 上传单篇 PDF — `POST /upload`

上传单个 PDF，自动完成解析 → 分类 → 结构化 → 持久化，返回 `doc_id`。

```bash
curl -X POST http://localhost:8000/api/v1/upload \
  -F "file=@paper_standard.pdf"
```

```json
{
  "status": "success",
  "filename": "paper_standard.pdf",
  "doc_id": "a1b2c3d4e5f6",
  "pdf_type": "math_heavy",
  "metadata": {"Title": "...", "Authors": "...", "DOI": "..."},
  "chapters_count": 8,
  "media_summary": {"images": 6, "tables": 3, "equations": 12}
}
```

### ② 批量处理 — `POST /batch_process`

一次性上传多份 PDF 进入处理管线，返回每个文件的处理结果与成功/失败统计。

```bash
curl -X POST http://localhost:8000/api/v1/batch_process \
  -F "files=@paper1.pdf" \
  -F "files=@paper2.pdf"
```

### ③ 列出文档 — `GET /documents`

返回所有已入库文档的摘要信息（doc_id、文件名、类型、元数据、上传时间）。

### ④ 获取单篇文档 — `GET /documents/{doc_id}`

返回某篇文档的完整结构化内容，含 Markdown 正文、章节大纲、富媒体清单。

### ⑤ 科研问答检索 — `POST /rag/ask`

基于已入库文献做 TF-IDF 语义检索，返回相关段落上下文及来源信息，上层平台可拼接 LLM 生成最终答案。

```bash
curl -X POST "http://localhost:8000/api/v1/rag/ask?query=main+contribution&doc_id=a1b2c3d4e5f6&top_k=3"
```

| 参数 | 说明 |
|------|------|
| `query` | 用户的科研问题（必填） |
| `doc_id` | 限定在某篇文档内检索（可选，不填则全局检索） |
| `top_k` | 召回的段落数量，默认 3 |

## 智能类型分类

`PDFMinerAgent.determine_pdf_type()` 依据提取的结构化特征自动判定 PDF 类型：

| 类型 | 判定条件 | 适用场景 |
|------|----------|----------|
| `math_heavy` | 公式 ≥ 3，或含 `$$` / `\begin{equation}` | 数学 / 理论型论文 |
| `table_heavy` | 表格 ≥ 3，或含 `<table>` | 数据 / 实验报告 |
| `figure_rich` | 图片 ≥ 5 | 图文 / 报告型文献 |
| `standard_academic` | 以上均不满足 | 标准学术论文 |

## RAG 检索原理

`RAGService` 采用零向量库的轻量实现：

1. **段落切分**：按空行 / Markdown 标题切分，超长段落（>500 字符）按句子进一步拆分至约 300 字符。
2. **TF-IDF 向量化**：对中英文混合文本分词，构建 TF-IDF 特征（使用平滑 IDF）。
3. **余弦召回**：对用户问题做同样向量化，计算余弦相似度，返回 Top-K 相关段落。
4. **上下文拼接**：将命中段落组织成可直接喂给 LLM 的上下文，并附带来源（doc_id / 文件名 / 相似度分数）。

索引在首次检索时惰性构建，新文档入库后自动失效重建。

## 测试

测试需先启动服务，并准备测试 PDF（默认从上级 `test_pdfs/` 目录读取，可在脚本中修改 `PDF_DIR`）。

```bash
# 1. 启动服务
python -m app.main

# 2. API 接口功能测试
python -m tests.test_agent_api

# 3. 端到端集成测试 + 量化对比 (MinerU Agent vs PyPDF2)
python -m tests.test_e2e
```

端到端测试覆盖三个集成验证场景：文献上传流程、科研问答增强（RAG）、批量文献处理，并与 PyPDF2 纯文本基线在结构化能力上做量化对比。

MinerU 部署与多类 PDF 能力验证可使用：

```bash
bash tests/test_mineru_capabilities.sh
```

## 运行时数据

运行时产生的数据存放在 `data/` 目录下，已通过 `.gitignore` 忽略：

- `data/uploads/` — 上传的原始 PDF
- `data/output/` — MinerU 解析产物（Markdown + content_list.json + images）
- `data/document_store/` — 结构化文档存储（`index.json` + 各文档 `doc_id.json`）

## 路线图

- 接入真实启元平台对接（当前已通过 CORS + Swagger 预留集成接口）
-(已支持作者/DOI 抽取，可进一步扩展摘要、参考文献)
- RAG 检索升级为向量召回（可选 sentence-transformers）
- 支持扫描版 / 图文混排 PDF 的 OCR 后处理增强

## License

本项目仅用于课程学习与学术交流。
