"""
PDF/DOCX → 纯文本，保留 PDF 页码标记。
用法:
  python extract-text.py [--workdir DIR] [输入文件]
不传输入文件时，扫描 <workdir>/1-输入/ 下所有 pdf/docx；
输出统一写到 <workdir>/2-过程输出/<原名>-纯文本.txt。
"""

import argparse
import os
import sys


def extract_pdf(filepath):
    import fitz
    doc = fitz.open(filepath)
    pages = []
    for i, page in enumerate(doc, 1):
        text = page.get_text(sort=True)
        if text.strip():
            pages.append(f"[第{i}页]\n{text.strip()}")
    doc.close()
    return "\n\n".join(pages)


def extract_docx(filepath):
    # 仅提取段落文本，表格内容未包含（已知限制，待优化）
    from docx import Document
    doc = Document(filepath)
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def process_file(filepath, output_dir):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        text = extract_pdf(filepath)
    elif ext == ".docx":
        text = extract_docx(filepath)
    elif ext == ".doc":
        raise ValueError("不支持 .doc 旧格式，请先另存为 .docx")
    else:
        raise ValueError(f"不支持的文件格式: {ext}")

    basename = os.path.splitext(os.path.basename(filepath))[0]
    outpath = os.path.join(output_dir, f"{basename}-纯文本.txt")
    os.makedirs(output_dir, exist_ok=True)
    with open(outpath, "w", encoding="utf-8") as f:
        f.write(text)
    return outpath


def main():
    parser = argparse.ArgumentParser(description="PDF/DOCX → 纯文本")
    parser.add_argument("input_file", nargs="?", help="单个输入文件（缺省则批量扫描 1-输入/）")
    parser.add_argument("--workdir", default=os.getcwd(), help="工作目录，默认当前目录")
    args = parser.parse_args()

    workdir = os.path.abspath(args.workdir)
    input_dir = os.path.join(workdir, "1-输入")
    output_dir = os.path.join(workdir, "2-过程输出")

    if args.input_file:
        filepath = args.input_file
        if not os.path.isabs(filepath) and not os.path.exists(filepath):
            candidate = os.path.join(workdir, filepath)
            if os.path.exists(candidate):
                filepath = candidate
        outpath = process_file(filepath, output_dir)
        print(f"已提取: {os.path.basename(filepath)} → {outpath}")
        return

    if not os.path.isdir(input_dir):
        print(f"[extract-text] 输入目录不存在: {input_dir}")
        sys.exit(1)

    supported = {".pdf", ".docx"}
    files = [
        f for f in sorted(os.listdir(input_dir))
        if os.path.splitext(f)[1].lower() in supported
    ]
    if not files:
        print("[extract-text] 未在 1-输入/ 找到 pdf/docx 文件")
        return

    for f in files:
        outpath = process_file(os.path.join(input_dir, f), output_dir)
        print(f"已提取: {f} → {os.path.basename(outpath)}")


if __name__ == "__main__":
    main()
