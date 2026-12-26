"""Portable CSV, printable HTML, Word (.docx) Action Plan, and review comparison."""
from __future__ import annotations

import csv
import io
import json
from html import escape
from urllib.parse import urlsplit

from .diff_analyzer import analyze_passage_diff

NOTICE = ("Kết quả truy hồi và nhãn máy chỉ là gợi ý đọc; không xác nhận vi phạm. "
          "Danh mục có nguồn và mốc kiểm tra riêng, không bao phủ mọi văn bản hoặc tình huống áp dụng. "
          "Nhãn máy chưa qua người rà soát độc lập.")


def safe_url(value):
    return str(value) if urlsplit(str(value or "")).scheme in ("http", "https") else ""


def spreadsheet_cell(value):
    text = str(value if value is not None else "")
    # Excel can execute formulas even in quoted CSV fields.
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def report_csv(run):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["review_id", "created_at", "dataset", "change_id", "query_type", "query",
                     "rank", "score", "document", "section", "passage_id", "text", "label",
                     "heuristic_confidence", "reason", "label_source", "label_status",
                     "source_url", "source_file", "source_document_status", "dataset_note", "workspace_id", "company_name", "intake_failed_files", "intake_processed_at", "catalog_version", "catalog_checked_on",
                     "current_law_title", "current_law_source", "legal_effective_date", "legal_checked_on",
                     "retrieval_method", "score_method", "bm25_score", "dense_score",
                     "encoder_model", "encoder_revision", "encoder_max_length", "input_hashes",
                     "retrieval_runtime"])
    for group in run["groups"]:
        for row in group["results"]:
            values = [run["id"], run["created_at"], run["dataset"],
                      (group.get("change") or {}).get("id", ""), group["query_type"], group["query"],
                      row["rank"], row["score"], row.get("title", ""), row.get("section", ""),
                      row["id"], row["text"], row.get("weak_label", ""),
                      row.get("weak_confidence", ""), row.get("weak_reason", ""),
                      row.get("label_source", ""), row.get("label_status", ""),
                      row.get("source_url", ""), row.get("source_file", ""),
                      row.get("source_document_status", ""), run.get("dataset_note", ""),
                      run.get("workspace_id", run["dataset"]), run.get("workspace_name", run["dataset"]),
                      "; ".join(item["file"] for item in (run.get("intake") or {}).get("files", [])
                                if item["status"] == "failed"),
                      (run.get("intake") or {}).get("processed_at", ""),
                      (run.get("catalog") or {}).get("version", ""),
                      (run.get("catalog") or {}).get("as_of", ""),
                      (group.get("change") or {}).get("current_law_title", ""),
                      (group.get("change") or {}).get("source_url", ""),
                      (group.get("change") or {}).get("effective_date", ""),
                      (group.get("change") or {}).get("checked_on", ""),
                      run.get("method", "BM25"), row.get("score_method", "BM25"),
                      row.get("bm25_score", row["score"] if row.get("score_method", "BM25") == "BM25" else ""),
                      row.get("dense_score", ""),
                      ((run.get("runtime") or {}).get("encoder") or {}).get("model", ""),
                      ((run.get("runtime") or {}).get("encoder") or {}).get("revision", ""),
                      ((run.get("runtime") or {}).get("encoder") or {}).get("max_length", ""),
                      json.dumps(run.get("input_hashes") or {}, ensure_ascii=False, sort_keys=True),
                      json.dumps(run.get("runtime") or {}, ensure_ascii=False, sort_keys=True)]
            writer.writerow([spreadsheet_cell(value) for value in values])
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def report_html(run):
    e = lambda value: escape(str(value if value is not None else ""), quote=True)
    parts = ['<!doctype html><html lang="vi"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>Báo cáo rà soát chính sách</title>',
             '<style>body{font:15px/1.65 Arial,sans-serif;max-width:1000px;margin:40px auto;padding:0 24px;color:#173c40}h1,h2{line-height:1.3}article{border:1px solid #dce6e3;padding:18px;margin:14px 0;break-inside:avoid}pre{white-space:pre-wrap;font:inherit}small,.meta{color:#617879}.notice{padding:14px;background:#edf5f2}a{color:#117d70}details{margin:12px 0}@media print{body{margin:0;max-width:none}details{display:block}details>*{display:block}}</style>',
             '<h1>Báo cáo rà soát chính sách nhân sự</h1>',
             '<p class="meta">' + e(run["created_at"]) + ' · ' + e(run.get("workspace_name", run["dataset"])) + ' · ' + e(run["id"]) + '</p>',
             '<p class="notice">' + e(run.get("notice", NOTICE)) + '</p>',
             '<p>' + e(run.get("dataset_note", "")) + '</p>']
    parts.append('<p><b>Phương pháp:</b> ' + e(run.get("method", "BM25")) + '</p>')
    runtime = run.get("runtime") or {}
    if runtime:
        encoder = runtime.get("encoder") or {}
        parts.append('<p class="meta">Mô hình: ' + e(encoder.get("model", "")) +
                     ' · revision ' + e(encoder.get("revision", "")) +
                     ' · thiết bị ' + e(runtime.get("device", "")) +
                     ' · thời gian ' + e(runtime.get("total_seconds", "")) + ' giây.</p>')
        parts.append('<p class="meta">' + e(runtime.get("truncation_note", "")) + ' ' +
                     e(runtime.get("scores_note", "")) + '</p>')
        parts.append('<details><summary>Cấu hình và dấu vân tay dữ liệu</summary><pre>' +
                     e(json.dumps({"input_hashes": run.get("input_hashes"), "runtime": runtime},
                                  ensure_ascii=False, indent=2)) + '</pre></details>')
    catalog = run.get("catalog") or {}
    if catalog.get("as_of"):
        parts.append('<p><b>Danh mục đối chiếu:</b> ' + e(catalog.get("title", "")) +
                     ' · phiên bản ' + e(catalog.get("version", "")) +
                     ' · mốc kiểm tra ' + e(catalog["as_of"]) + '</p>')
        selected_ids = {(group.get("change") or {}).get("id") for group in run["groups"]}
        upcoming = [item for item in catalog.get("upcoming", [])
                    if selected_ids.intersection(item.get("related_ids", []))]
        for item in upcoming:
            parts.append('<p class="notice"><b>Sắp áp dụng: ' + e(item["title"]) +
                         '</b> · ' + e(item["effective_date"]) + '. ' + e(item["note"]) + '</p>')
    elif catalog.get("scope"):
        parts.append('<p>' + e(catalog["scope"]) + '</p>')
    intake = run.get("intake")
    if intake:
        parts.append('<p>Bộ tài liệu tại thời điểm rà soát: ' + e(intake["indexed"]) +
                     ' tệp đọc được / ' + e(intake["uploaded"]) + ' tệp đã lưu.</p>')
        failures = [item for item in intake["files"] if item["status"] == "failed"]
        if failures:
            parts.append('<div class="notice"><b>Tệp chưa được đưa vào rà soát:</b><ul>')
            parts.extend('<li>' + e(item["file"]) + ': ' + e(item.get("error", "")) + '</li>'
                         for item in failures)
            parts.append('</ul></div>')
    matches = [row for group in run["groups"] for row in group["results"]]
    counts = {"1": 0, "uncertain": 0, "0": 0}
    for row in matches:
        label = str(row.get("weak_label", ""))
        counts[label if label in ("1", "0") else "uncertain"] += 1
    empty = sum(not group["results"] for group in run["groups"])
    parts.append('<h2>Tóm tắt lượt rà soát</h2><p>Phạm vi: ' + e(len(run["groups"])) +
                 ' truy vấn · ' + e(len(matches)) + ' kết quả theo từng thay đổi · ' +
                 e(len({row["id"] for row in matches})) + ' đoạn khác nhau.</p><p>Liên quan: ' +
                 e(counts["1"]) + ' · Cần xem xét thêm: ' + e(counts["uncertain"]) +
                 ' · Ít tín hiệu liên quan: ' + e(counts["0"]) + '</p><p>' + e(empty) +
                 ' truy vấn chưa có kết quả trong kho. Đây không phải xác nhận tuân thủ.</p>')
    labels = {"1": "Có liên quan", "0": "Chưa thấy tín hiệu liên quan mạnh", "uncertain": "Cần xem xét thêm"}
    for group in run["groups"]:
        change = group.get("change") or {}
        parts.append('<h2>' + e(change.get("id", "Truy vấn riêng")) + ' · ' +
                     e(change.get("display_name", change.get("change_name", ""))) + '</h2>')
        parts.append('<p><b>Truy vấn:</b> ' + e(group["query"]) + '</p>')
        if change:
            if change.get("checked_on"):
                parts.append('<p class="meta">Căn cứ: ' + e(change.get("current_law_title", "")) +
                             ' · áp dụng từ ' + e(change.get("effective_date", "")) +
                             ' · kiểm tra nguồn ' + e(change["checked_on"]) +
                             '. Nội dung bên dưới có thể là tóm tắt; cần đọc văn bản gốc.</p>')
            parts.append('<details open><summary>Đối chiếu điều khoản mẫu</summary><p><b>Cũ:</b> ' +
                         e(change.get("old_locator", "")) + '</p><pre>' + e(change.get("old_text", "")) +
                         '</pre><p><b>Mới:</b> ' + e(change.get("new_locator", "")) + '</p><pre>' +
                         e(change.get("new_text", "")) + '</pre></details>')
            for field, label in (("old_source_url", "Nguồn điều khoản cũ"),
                                 ("source_url", "Nguồn điều khoản mới")):
                url = safe_url(change.get(field))
                if url:
                    parts.append('<p><a href="' + e(url) + '">' + label + '</a></p>')
        if not group["results"]:
            parts.append('<p>Không có kết quả phù hợp trong lượt tìm này.</p>')
        for row in group["results"]:
            source = safe_url(row.get("source_url"))
            parts.append('<article><b>#' + e(row["rank"]) + ' · ' + e(row.get("title", "")) +
                         '</b><p class="meta">' + e(row.get("section", "")) + ' · ' + e(row["id"]) +
                         ' · ' + e(row.get("score_method", "BM25")) + ' ' + e(row["score"]) + '</p><pre>' + e(row["text"]) + '</pre>')
            if row.get("score_method") == "RRF":
                parts.append('<p class="meta">BM25 ' + e(row.get("bm25_score", "")) +
                             ' · cosine ' + e(row.get("dense_score", "")) +
                             '. Điểm không phải xác suất liên quan.</p>')
            if source:
                parts.append('<p><a href="' + e(source) + '">Văn bản nguồn</a> · ' +
                             e(row.get("source_document_status", "")) + '</p>')
            else:
                parts.append('<p class="meta">Tệp nguồn: ' + e(row.get("source_file", "")) + '</p>')
            parts.append('<p><b>' + ('Người dùng đã xem: ' if row.get("label_source") == "USER_REVIEW" else 'Máy gợi ý: ') +
                         e(labels.get(row.get("weak_label"), "Chưa gán nhãn")) + '</b></p><p>' +
                         e(row.get("weak_reason", "")) + '</p><small>' +
                         e(row.get("label_status", "")) + '</small></article>')
    parts.append('<p class="meta">Mở tệp này bằng trình duyệt và chọn In / Lưu PDF để nộp báo cáo.</p></html>')
    return "".join(parts).encode("utf-8")


def _set_cell_shading(cell, fill_hex: str) -> None:
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_table_borders(table, color: str = "CBD5E1") -> None:
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    table._tbl.tblPr.append(borders)


def report_docx(run: dict, only_relevant: bool = False) -> bytes:
    """Export a corporate Word (.docx) legal review or Action Plan report."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.7)
        section.bottom_margin = Inches(0.7)
        section.left_margin = Inches(0.65)
        section.right_margin = Inches(0.65)

    normal = doc.styles["Normal"]
    normal.font.name = "Segoe UI"
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    title_text = (
        "BẢNG ĐỀ XUẤT SỬA ĐỔI TÀI LIỆU NỘI BỘ (ACTION PLAN)"
        if only_relevant
        else "BÁO CÁO RÀ SOÁT TÁC ĐỘNG THAY ĐỔI PHÁP LUẬT"
    )
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = h.add_run(title_text)
    r.bold = True
    r.font.size = Pt(14.5)
    r.font.color.rgb = RGBColor(0x0F, 0x29, 0x4A)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_run = sub.add_run(
        f"Kho tài liệu: {run.get('workspace_name', run.get('dataset', ''))}  ·  "
        f"Mã báo cáo: #{str(run.get('id', ''))[:8]}  ·  "
        f"Ngày lập: {str(run.get('created_at', ''))[:19].replace('T', ' ')}"
    )
    sub_run.font.size = Pt(9.5)
    sub_run.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    matches = [row for g in run.get("groups", []) for row in g.get("results", [])]
    pos_count = sum(1 for m in matches if str(m.get("weak_label", "")) == "1")
    unc_count = sum(1 for m in matches if str(m.get("weak_label", "")) not in ("1", "0"))
    app_count = sum(
        1 for m in matches
        if m.get("label_source") == "USER_REVIEW" and m.get("label_status") == "legal_approved"
    )
    cat = run.get("catalog") or {}
    meta_p = doc.add_paragraph()
    meta_p.paragraph_format.space_before = Pt(4)
    meta_p.paragraph_format.space_after = Pt(4)
    for lbl, val in (
        ("Phương pháp truy hồi: ", str(run.get("method", "BM25"))),
        ("  |  Danh mục pháp luật: ", f"{cat.get('version', '—')} (mốc {cat.get('as_of', '—')})"),
        ("\nTổng hợp kết quả: ", f"{len(run.get('groups', []))} chủ đề · {pos_count} Liên quan · {unc_count} Cần xem thêm · {app_count} đã Pháp chế phê duyệt (Cấp 2)"),
    ):
        rb = meta_p.add_run(lbl)
        rb.bold = True
        rb.font.size = Pt(9.5)
        rv = meta_p.add_run(val)
        rv.font.size = Pt(9.5)

    notice_p = doc.add_paragraph()
    notice_p.paragraph_format.space_after = Pt(8)
    nr = notice_p.add_run("Lưu ý: " + str(run.get("notice", NOTICE)))
    nr.italic = True
    nr.font.size = Pt(8.5)
    nr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table)
    headers = [
        "STT & Tài liệu / Vị trí",
        "Nội dung hiện tại trong nội quy",
        "Quy định hiện hành & Điểm khác biệt",
        "Đề xuất xử lý & Trạng thái duyệt",
    ]
    col_widths = [Inches(1.45), Inches(2.25), Inches(2.05), Inches(1.45)]
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        hdr_cells[idx].width = col_widths[idx]
        _set_cell_shading(hdr_cells[idx], "1E3A5F")
        p = hdr_cells[idx].paragraphs[0]
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        run_h = p.add_run(text)
        run_h.bold = True
        run_h.font.size = Pt(9)
        run_h.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    label_names = {"1": "Liên quan", "uncertain": "Cần xem thêm", "0": "Ít tín hiệu"}
    row_num = 0
    for group in run.get("groups", []):
        change = group.get("change") or {}
        topic = change.get("display_name") or change.get("change_name") or group.get("query", "Truy vấn riêng")
        locator = change.get("new_locator") or ""
        law_title = change.get("current_law_title") or ""
        eff_date = change.get("effective_date") or ""
        for item in group.get("results", []):
            row_num += 1
            cells = table.add_row().cells
            for idx, w in enumerate(col_widths):
                cells[idx].width = w
                if row_num % 2 == 0:
                    _set_cell_shading(cells[idx], "F8FAFC")

            # Col 1: STT & Doc/Section
            p0 = cells[0].paragraphs[0]
            p0.paragraph_format.space_before = Pt(3)
            p0.paragraph_format.space_after = Pt(3)
            r0a = p0.add_run(f"#{row_num} · {item.get('title') or item.get('document_id') or ''}\n")
            r0a.bold = True
            r0a.font.size = Pt(8.8)
            r0b = p0.add_run(
                f"{item.get('section', '')}\nMã đoạn: {item.get('id', '')}\n"
                f"{item.get('score_method', 'BM25')}: {item.get('score', '')}"
            )
            r0b.font.size = Pt(8.2)
            r0b.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

            # Col 2: Current passage text
            p1 = cells[1].paragraphs[0]
            p1.paragraph_format.space_before = Pt(3)
            p1.paragraph_format.space_after = Pt(3)
            excerpt = str(item.get("text", "")).strip()
            if len(excerpt) > 650:
                excerpt = excerpt[:650].rstrip() + "…"
            r1 = p1.add_run(excerpt)
            r1.font.size = Pt(8.6)

            # Col 3: Legal rule & grounded diff
            p2 = cells[2].paragraphs[0]
            p2.paragraph_format.space_before = Pt(3)
            p2.paragraph_format.space_after = Pt(3)
            r2a = p2.add_run(f"{change.get('id', '')} · {topic}\n")
            r2a.bold = True
            r2a.font.size = Pt(8.6)
            ref_parts = [x for x in (law_title, locator, f"Hiệu lực: {eff_date}" if eff_date else "") if x]
            if ref_parts:
                r2ref = p2.add_run(" · ".join(ref_parts) + "\n")
                r2ref.font.size = Pt(8.0)
                r2ref.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
            diff = analyze_passage_diff(change, item) if change else None
            if diff and diff.get("mismatches"):
                for mm in diff["mismatches"][:3]:
                    rmm = p2.add_run(f"• Lệch mốc: {mm['passage']} → {mm['expected']}\n")
                    rmm.bold = True
                    rmm.font.size = Pt(8.3)
                    rmm.font.color.rgb = RGBColor(0xB9, 0x1C, 0x1C)
            elif diff and diff.get("findings"):
                rfd = p2.add_run("• " + diff["findings"][0])
                rfd.font.size = Pt(8.3)
            else:
                rq = p2.add_run(str(group.get("query", ""))[:220])
                rq.font.size = Pt(8.3)

            # Col 4: Recommendation & Approval status
            p3 = cells[3].paragraphs[0]
            p3.paragraph_format.space_before = Pt(3)
            p3.paragraph_format.space_after = Pt(3)
            lbl = label_names.get(str(item.get("weak_label", "")), "Cần xem thêm")
            is_user = item.get("label_source") == "USER_REVIEW"
            is_app = is_user and item.get("label_status") == "legal_approved"
            tier = "Pháp chế phê duyệt (Cấp 2)" if is_app else ("Chuyên viên rà soát (Cấp 1)" if is_user else "Hệ thống gợi ý")
            r3a = p3.add_run(f"{lbl}\n")
            r3a.bold = True
            r3a.font.size = Pt(8.8)
            r3a.font.color.rgb = RGBColor(0x15, 0x80, 0x3D) if is_app else RGBColor(0x1D, 0x4E, 0xD8)
            r3b = p3.add_run(f"[{tier}]\n")
            r3b.font.size = Pt(8.0)
            r3b.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
            note = str(item.get("weak_reason") or (diff.get("suggested_note", "") if diff else "")).strip()
            if note:
                r3c = p3.add_run(note[:280])
                r3c.font.size = Pt(8.3)

    if row_num == 0:
        empty_row = table.add_row().cells
        merged = empty_row[0].merge(empty_row[3])
        p = merged.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("Không có đoạn nào thuộc phạm vi xuất báo cáo này.").italic = True

    doc.add_paragraph()
    sig = doc.add_table(rows=1, cols=2)
    sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, (role_title, sub_title) in enumerate((
        ("CHUYÊN VIÊN RÀ SOÁT (CẤP 1)", "(Ký, ghi rõ họ tên)"),
        ("PHÁP CHẾ PHÊ DUYỆT (CẤP 2)", "(Ký, ghi rõ họ tên)"),
    )):
        c = sig.rows[0].cells[idx]
        c.width = Inches(3.6)
        ps = c.paragraphs[0]
        ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rs1 = ps.add_run(role_title + "\n")
        rs1.bold = True
        rs1.font.size = Pt(9.5)
        rs2 = ps.add_run(sub_title + "\n\n\n")
        rs2.italic = True
        rs2.font.size = Pt(8.5)
        rs2.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def compare_review_runs(base_run: dict, target_run: dict) -> dict:
    """Compare two saved review snapshots (e.g. before vs. after policy revision)."""
    def summarize_topics(run: dict) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for g in run.get("groups", []):
            ch = g.get("change") or {}
            key = ch.get("id") or g.get("query") or "custom"
            rec = out.setdefault(key, {
                "change_id": key,
                "display_name": ch.get("display_name") or ch.get("change_name") or g.get("query", "Truy vấn riêng"),
                "domain_label": ch.get("domain_label") or "Lao động & Nhân sự",
                "relevant": 0,
                "uncertain": 0,
                "approved": 0,
                "docs": set(),
            })
            for item in g.get("results", []):
                lbl = str(item.get("weak_label", ""))
                if lbl == "1":
                    rec["relevant"] += 1
                    rec["docs"].add(item.get("title") or item.get("document_id") or "")
                elif lbl != "0":
                    rec["uncertain"] += 1
                    rec["docs"].add(item.get("title") or item.get("document_id") or "")
                if item.get("label_source") == "USER_REVIEW" and item.get("label_status") == "legal_approved":
                    rec["approved"] += 1
        return out

    base_map = summarize_topics(base_run)
    target_map = summarize_topics(target_run)
    all_keys = list(dict.fromkeys(list(base_map.keys()) + list(target_map.keys())))

    topics = []
    counts = {"resolved": 0, "improved": 0, "persisting": 0, "new": 0, "worsened": 0, "clear": 0}
    base_rel_total = target_rel_total = 0
    base_unc_total = target_unc_total = 0
    base_app_total = target_app_total = 0

    for key in all_keys:
        b = base_map.get(key) or {"relevant": 0, "uncertain": 0, "approved": 0, "docs": set()}
        t = target_map.get(key) or {"relevant": 0, "uncertain": 0, "approved": 0, "docs": set()}
        meta = target_map.get(key) or base_map[key]
        br, tr = b["relevant"], t["relevant"]
        bu, tu = b["uncertain"], t["uncertain"]
        base_rel_total += br
        target_rel_total += tr
        base_unc_total += bu
        target_unc_total += tu
        base_app_total += b["approved"]
        target_app_total += t["approved"]

        if br > 0 and tr == 0:
            status = "resolved"
        elif tr < br:
            status = "improved"
        elif br == 0 and tr > 0:
            status = "new"
        elif tr > br:
            status = "worsened"
        elif br > 0 and tr == br:
            status = "persisting"
        else:
            status = "clear"
        counts[status] += 1
        if status != "clear" or bu > 0 or tu > 0:
            topics.append({
                "change_id": key,
                "display_name": meta["display_name"],
                "domain_label": meta["domain_label"],
                "base_relevant": br,
                "target_relevant": tr,
                "delta_relevant": tr - br,
                "base_uncertain": bu,
                "target_uncertain": tu,
                "status": status,
                "base_docs": sorted(d for d in b["docs"] if d),
                "target_docs": sorted(d for d in t["docs"] if d),
            })

    order = {"resolved": 0, "new": 1, "worsened": 2, "improved": 3, "persisting": 4, "clear": 5}
    topics.sort(key=lambda x: (order.get(x["status"], 9), -abs(x["delta_relevant"]), x["change_id"]))

    return {
        "base": {
            "id": base_run.get("id", ""),
            "title": base_run.get("title", ""),
            "created_at": base_run.get("created_at", ""),
            "method": base_run.get("method", "BM25"),
            "workspace_name": base_run.get("workspace_name", base_run.get("dataset", "")),
        },
        "target": {
            "id": target_run.get("id", ""),
            "title": target_run.get("title", ""),
            "created_at": target_run.get("created_at", ""),
            "method": target_run.get("method", "BM25"),
            "workspace_name": target_run.get("workspace_name", target_run.get("dataset", "")),
        },
        "summary": {
            "base_relevant": base_rel_total,
            "target_relevant": target_rel_total,
            "delta_relevant": target_rel_total - base_rel_total,
            "base_uncertain": base_unc_total,
            "target_uncertain": target_unc_total,
            "delta_uncertain": target_unc_total - base_unc_total,
            "base_approved": base_app_total,
            "target_approved": target_app_total,
            "resolved_topics": counts["resolved"],
            "improved_topics": counts["improved"],
            "persisting_topics": counts["persisting"],
            "new_topics": counts["new"],
            "worsened_topics": counts["worsened"],
        },
        "topics": topics,
    }

