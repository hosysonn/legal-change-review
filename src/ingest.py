"""Import local HR documents into retrieval-ready passages; no network access."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

SUPPORTED = {".docx", ".txt", ".pdf"}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
STRUCT_HEADING_RE = re.compile(r"^(?:CHƯƠNG|PHẦN|MỤC)\s+[IVXLCDM\d]+\b", re.IGNORECASE)
ARTICLE_START_RE = re.compile(r"^(?:Điều\s+\d+[\.\:\-]?|\d+\.\s+[^\d\s])")


def paragraph_text(element) -> str:
    parts = []
    for node in element.iter():
        if node.tag == W + "t":
            parts.append(node.text or "")
        elif node.tag == W + "tab":
            parts.append(" ")
        elif node.tag in (W + "br", W + "cr"):
            parts.append(" ")
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def read_docx(path: Path) -> list[tuple[str, str]]:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    body = root.find(W + "body")
    if body is None:
        return []
    blocks = []
    for element in body:
        if element.tag == W + "p":
            text = paragraph_text(element)
            if not text:
                continue
            style = element.find(f"{W}pPr/{W}pStyle")
            style_id = style.attrib.get(W + "val", "") if style is not None else ""
            kind = "heading" if style_id.lower().startswith(("heading", "title", "subtitle")) else "text"
            blocks.append((kind, text))
        elif element.tag == W + "tbl":
            raw_rows = []
            for row in element.findall(f"{W}tr"):
                cells = [
                    " ".join(paragraph_text(p) for p in cell.findall(f"{W}p") if paragraph_text(p)).strip()
                    for cell in row.findall(f"{W}tc")
                ]
                if any(cells):
                    raw_rows.append(cells)
            if not raw_rows:
                continue
            headers = raw_rows[0] if len(raw_rows) >= 2 and len(raw_rows[0]) >= 2 else None
            start_idx = 1 if headers else 0
            for r in raw_rows[start_idx:]:
                if headers and len(r) == len(headers):
                    pairs = [f"{h}: {v}" for h, v in zip(headers, r) if v]
                    line = "[Bảng] " + " | ".join(pairs) if pairs else ""
                else:
                    line = " | ".join(c for c in r if c)
                if line:
                    blocks.append(("text", line))
    if not blocks:
        # Optional local OCR fallback for scanned PDFs when pytesseract + pdf2image are installed.
        try:
            import pytesseract
            from pdf2image import convert_from_path
            for number, image in enumerate(convert_from_path(str(path)), 1):
                ocr_text = (pytesseract.image_to_string(image, lang="vie") or "").strip()
                for paragraph in re.split(r"\n\s*\n", ocr_text):
                    paragraph = re.sub(r"\s+", " ", paragraph).strip()
                    if paragraph:
                        blocks.append(("heading", f"Page {number} (OCR)"))
                        blocks.append(("text", paragraph))
        except Exception:
            pass
    return blocks


def read_pdf(path: Path) -> list[tuple[str, str]]:
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise RuntimeError("Đọc PDF cần cài pypdf: python -m pip install -r requirements-ingest.txt") from error
    blocks = []
    reader = PdfReader(str(path))
    for number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        for paragraph in re.split(r"\n\s*\n", text):
            paragraph = re.sub(r"\s+", " ", paragraph).strip()
            if paragraph:
                blocks.append(("heading", f"Page {number}"))
                blocks.append(("text", paragraph))
    if not blocks:
        # Optional local OCR fallback for scanned PDFs when pytesseract + pdf2image are installed.
        try:
            import pytesseract
            from pdf2image import convert_from_path
            for number, image in enumerate(convert_from_path(str(path)), 1):
                ocr_text = (pytesseract.image_to_string(image, lang="vie") or "").strip()
                for paragraph in re.split(r"\n\s*\n", ocr_text):
                    paragraph = re.sub(r"\s+", " ", paragraph).strip()
                    if paragraph:
                        blocks.append(("heading", f"Page {number} (OCR)"))
                        blocks.append(("text", paragraph))
        except Exception:
            pass
    return blocks


def read_txt(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    blocks: list[tuple[str, str]] = []
    for part in re.split(r"\n\s*\n", text):
        if not part.strip():
            continue
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in part.splitlines() if ln.strip()]
        buf: list[str] = []
        for ln in lines:
            if STRUCT_HEADING_RE.match(ln) and len(ln) <= 140 and not ARTICLE_START_RE.search(ln):
                if buf:
                    blocks.append(("text", " ".join(buf)))
                    buf = []
                blocks.append(("heading", ln))
            elif ARTICLE_START_RE.match(ln):
                if buf:
                    blocks.append(("text", " ".join(buf)))
                    buf = []
                buf.append(ln)
            else:
                buf.append(ln)
        if buf:
            blocks.append(("text", " ".join(buf)))
    return blocks


def split_long(text: str, limit: int, overlap: int = 150) -> list[str]:
    result = []
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    # Preserve leading article header (e.g. "Điều 9. Nghỉ lễ:") on continuation chunks
    art_match = re.match(r"^(Điều\s+\d+\.?\s*[^:\n]{0,70}[:.])\s+", text)
    prefix = (art_match.group(1) + " (tiếp) ") if art_match else ""
    step_overlap = max(0, min(overlap, limit // 4))
    pos = 0
    while pos < len(text):
        end = min(len(text), pos + limit)
        if end < len(text):
            cut = text.rfind(" ", pos + limit // 2, end + 1)
            if cut > pos:
                end = cut
        chunk = text[pos:end].strip()
        if chunk:
            if pos > 0 and prefix and not chunk.startswith(prefix[:10]):
                chunk = prefix + chunk
            result.append(chunk)
        if end >= len(text):
            break
        next_pos = max(pos + 1, end - step_overlap)
        ws = text.find(" ", next_pos)
        pos = (ws + 1) if (ws != -1 and ws < end) else next_pos
    return result


def passages_for(path: Path, source_root: Path, limit: int) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        blocks = read_docx(path)
    elif suffix == ".txt":
        blocks = read_txt(path)
    elif suffix == ".pdf":
        blocks = read_pdf(path)
    else:
        return []
    relative = path.relative_to(source_root).as_posix()
    digest = hashlib.sha1(relative.encode("utf-8")).hexdigest()[:10].upper()
    doc_id = "SRC-" + digest
    title = path.stem
    passages = []
    section = "Nội dung"
    pending = []
    pending_len = 0

    def flush():
        nonlocal pending, pending_len
        if not pending:
            return
        text = unicodedata.normalize("NFC", "\n".join(pending))
        passages.append({
            "id": f"{doc_id}-P{len(passages) + 1:04d}",
            "document_id": doc_id, "title": title, "section": section,
            "text": text, "synthetic": False, "source_file": relative,
        })
        pending, pending_len = [], 0

    for kind, block in blocks:
        if kind == "heading" or (STRUCT_HEADING_RE.match(block) and len(block) <= 140 and not ARTICLE_START_RE.search(block)):
            flush()
            section = block
            continue
        if ARTICLE_START_RE.match(block) and pending:
            flush()
        for piece in split_long(block, limit):
            if pending and pending_len + len(piece) + 1 > limit:
                flush()
            pending.append(piece)
            pending_len += len(piece) + 1
    flush()
    return passages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Thư mục tài liệu cục bộ")
    parser.add_argument("--output", type=Path, required=True, help="Đường dẫn documents.jsonl")
    parser.add_argument("--max-chars", type=int, default=1200, help="Độ dài tối đa gần đúng mỗi đoạn")
    parser.add_argument("--changes", type=Path, help="changes.jsonl for a blank annotation-pair table")
    parser.add_argument("--pairs-output", type=Path, help="Output CSV; defaults beside documents.jsonl")
    parser.add_argument("--force", action="store_true", help="Cho phép ghi đè file đầu ra")
    args = parser.parse_args()
    source_root = args.input.resolve()
    if not source_root.is_dir():
        parser.error(f"Không tìm thấy thư mục đầu vào: {source_root}")
    if args.max_chars < 200:
        parser.error("--max-chars phải từ 200 trở lên")
    output = args.output.resolve()
    pairs_output = (args.pairs_output or output.with_name("annotation_pairs.csv")).resolve()
    if args.pairs_output and not args.changes:
        parser.error("--pairs-output requires --changes")
    if args.changes and not args.changes.is_file():
        parser.error(f"Changes file not found: {args.changes}")
    if pairs_output == output:
        parser.error("documents.jsonl and annotation_pairs.csv must be separate files")
    if args.changes and pairs_output.exists() and not args.force:
        parser.error(f"Annotation CSV already exists; use --force to replace: {pairs_output}")
    if output.exists() and not args.force:
        parser.error(f"File đã tồn tại; dùng --force để ghi đè: {output}")
    files = sorted(path for path in source_root.rglob("*")
                   if path.is_file() and path.suffix.lower() in SUPPORTED)
    if not files:
        parser.error("Không tìm thấy DOCX, TXT hoặc PDF trong thư mục đầu vào")
    passages = []
    for path in files:
        passages.extend(passages_for(path, source_root, args.max_chars))
    if not passages:
        parser.error("Không trích xuất được văn bản; PDF scan cần OCR trước")
    ids = [row["id"] for row in passages]
    if len(ids) != len(set(ids)):
        parser.error("Phát hiện ID đoạn bị trùng")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in passages),
                      encoding="utf-8")
    if args.changes:
        changes = [json.loads(line) for line in args.changes.read_text(encoding="utf-8-sig").splitlines()
                   if line.strip()]
        fields = ["pair_id", "change_id", "change_name", "passage_id", "document_id",
                  "passage_title", "label", "reason", "annotator_id", "annotated_date",
                  "adjudication_status"]
        pairs_output.parent.mkdir(parents=True, exist_ok=True)
        with pairs_output.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for change in changes:
                for passage in passages:
                    writer.writerow({"pair_id": f"{change['id']}__{passage['id']}",
                                     "change_id": change["id"],
                                     "change_name": change.get("change_name", change["id"]),
                                     "passage_id": passage["id"],
                                     "document_id": passage["document_id"],
                                     "passage_title": passage["title"],
                                     "label": "", "reason": "", "annotator_id": "",
                                     "annotated_date": "", "adjudication_status": "not_annotated"})
        print(f"Created {len(changes) * len(passages)} blank annotation pairs at {pairs_output}")
    print(f"Đã trích {len(passages)} đoạn từ {len(files)} tệp vào {output}")
    print("Kiểm tra PDF scan/OCR và rà soát chất lượng trích xuất trước khi gán nhãn.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as error:
        print(f"Lỗi nhập dữ liệu: {error}", file=sys.stderr)
        raise SystemExit(2)
