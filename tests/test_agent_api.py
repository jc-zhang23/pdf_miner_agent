"""API 接口功能测试：验证 /upload、/documents、/documents/{doc_id}、/rag/ask。

用法：
  先启动服务：python -m app.main
  再运行：    python -m tests.test_agent_api
"""
import os
import sys
import requests

BASE_URL = "http://localhost:8000/api/v1"


def test_upload(pdf_path: str):
    url = f"{BASE_URL}/upload"
    with open(pdf_path, "rb") as f:
        files = {"file": (os.path.basename(pdf_path), f, "application/pdf")}
        response = requests.post(url, files=files)

    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        # 注意：实际响应的 pdf_type / metadata 在顶层，无 "data" 包装
        print(f"Successfully processed: {data['filename']}")
        print(f"Detected PDF Type: {data.get('pdf_type')}")
        print("Metadata:", data.get("metadata"))
        return data.get("doc_id")
    else:
        print("Error:", response.text)
        return None


def test_documents():
    r = requests.get(f"{BASE_URL}/documents", timeout=10)
    print(f"[GET /documents] {r.status_code}, 共 {len(r.json().get('documents', []))} 篇")


def test_rag(doc_id: str):
    r = requests.post(
        f"{BASE_URL}/rag/ask",
        params={"query": "main contribution", "doc_id": doc_id, "top_k": 2},
        timeout=30,
    )
    data = r.json()
    print(f"[POST /rag/ask] {r.status_code}, 命中 {data.get('num_hits')} 段")


if __name__ == "__main__":
    try:
        requests.get("http://localhost:8000/", timeout=5)
    except Exception:
        print("服务未启动，请先运行: python -m app.main")
        sys.exit(1)

    test_pdf_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "test_pdfs", "paper_standard.pdf"
    )
    if os.path.exists(test_pdf_path):
        doc_id = test_upload(test_pdf_path)
        if doc_id:
            test_documents()
            test_rag(doc_id)
    else:
        print(f"缺少测试 PDF: {test_pdf_path}")
        sys.exit(1)
