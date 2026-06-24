#!/bin/bash
# 3.4.1 MinerU 部署与能力验证
# 选取至少5类不同学术PDF进行解析测试脚本示例

OUTPUT_DIR="./data/output/benchmark"
mkdir -p "$OUTPUT_DIR"

PDF_DIR="../../test_pdfs/pdfs"

# 我们预设您将这5类PDF放入 PDF_DIR, 例如:
# 1. standard.pdf (标准双栏)
# 2. theory_math.pdf (带大量公式)
# 3. exp_table.pdf (复杂表格实验报告)
# 4. scanned_mixed.pdf (扫描/图文混排)
# 5. problem.pdf (问题PDF)

for pdf_file in "$PDF_DIR"/*.pdf; do
    if [ -f "$pdf_file" ]; then
        echo "======================================"
        echo "正在验证: $pdf_file"
        echo "======================================"
        # 调用 MinerU magic-pdf 进行多模态解析
        magic-pdf -p "$pdf_file" -o "$OUTPUT_DIR"
    fi
done

echo "部署与能力验证（5类PDF）执行完毕。请检查 $OUTPUT_DIR 获取结果并撰写验证报告分析文档。"
