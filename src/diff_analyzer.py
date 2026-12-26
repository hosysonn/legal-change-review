"""Grounded Vietnamese legal-change diff analyzer (100% offline, optional local LLM)."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from urllib.request import Request, urlopen

QTY_RE = re.compile(
    r"\b(\d+(?:[.,]\d+)*)\s*"
    r"(ngày làm việc|ngày|giờ/tháng|giờ/năm|giờ|tháng|năm|tuổi|triệu đồng|triệu|đồng|%|lần)\b",
    re.IGNORECASE,
)

OUTDATED_CUES = (
    ("hợp đồng mùa vụ", "Nội quy còn nhắc 'hợp đồng mùa vụ' (BLLĐ 2019 đã bỏ loại hợp đồng dưới 12 tháng)."),
    ("mùa vụ dưới 12 tháng", "Nội quy còn đề cập hợp đồng mùa vụ dưới 12 tháng đã bị bãi bỏ."),
    ("thông báo mẫu con dấu", "Nội quy còn giữ thủ tục 'thông báo mẫu con dấu' (Luật DN 2020 đã bãi bỏ)."),
    ("thông báo mẫu dấu", "Nội quy còn giữ thủ tục thông báo mẫu dấu trước khi sử dụng."),
    ("chưa quy định", "Đoạn nội bộ ghi nhận 'chưa quy định' nội dung mà luật hiện hành yêu cầu."),
    ("chưa áp dụng", "Đoạn nội bộ ghi nhận 'chưa áp dụng' quy định mới."),
    ("chưa gửi bảng kê", "Nội quy chưa đáp ứng yêu cầu bắt buộc gửi bảng kê trả lương (Điều 95 khoản 3 BLLĐ)."),
    ("chưa lập hồ sơ đánh giá tác động", "Đoạn nội bộ nêu chưa lập hồ sơ đánh giá tác động dữ liệu cá nhân (DPIA)."),
    ("lưu trữ vĩnh viễn", "Cần đối chiếu nghĩa vụ xóa/hủy hồ sơ ứng viên không trúng tuyển theo Điều 25 Luật 91/2025."),
    ("hủy hóa đơn cũ", "Cần đối chiếu quy trình điều chỉnh/thay thế hóa đơn lập sai theo Nghị định 70/2025/NĐ-CP."),
    ("không thuộc diện tham gia bhxh", "Cần kiểm tra lại diện tham gia BHXH bắt buộc từ đủ 01 tháng & không trọn thời gian (Luật BHXH 2024)."),
    ("phạt vi phạm 10%", "Mức phạt vi phạm 10% vượt trần 08% giá trị phần nghĩa vụ bị vi phạm đối với hợp đồng thương mại (Điều 301 Luật Thương mại)."),
    ("phạt vi phạm 12%", "Mức phạt 12% cần đối chiếu xem có thuộc hợp đồng xây dựng vốn nhà nước hay vượt trần 08% của hợp đồng thương mại."),
    ("chưa phân loại rác", "Luật Bảo vệ môi trường 72/2020/QH15 yêu cầu bắt buộc phân loại chất thải rắn sinh hoạt thành 03 nhóm tại nguồn."),
    ("gom chung vào một thùng", "Quy định gom chung rác thải trái yêu cầu phân loại chất thải tại nguồn 03 nhóm & tách riêng chất thải nguy hại (Luật BVMT & NĐ 05/2025)."),
    ("mặc định đồng ý", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 khẳng định sự im lặng hoặc mặc định không được coi là sự đồng ý xử lý dữ liệu."),
    ("không cần lập dpia", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 bắt buộc lập hồ sơ đánh giá tác động (DPIA) khi xử lý và chuyển dữ liệu cá nhân ra nước ngoài."),
    ("không cần đăng ký hay thông báo", "Cần rà soát nghĩa vụ đăng ký/thông báo chương trình khuyến mại vượt trần hoặc mang tính may rủi (NĐ 128/2024/NĐ-CP)."),
    ("trình bày lý do chính đáng", "Bộ luật Lao động 2019 (Điều 35) bỏ yêu cầu NLĐ phải có lý do khi đơn phương chấm dứt HĐLĐ, chỉ cần bảo đảm thời hạn báo trước."),
    ("dưới 20 triệu đồng được phép chi trực tiếp bằng tiền mặt", "Luật Thuế GTGT 48/2024/QH15 (Điều 14) yêu cầu chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào kể cả dưới 20 triệu đồng (trừ trường hợp đặc thù)."),
)

LAW_MANDATE_CUES = (
    "bat buoc", "phai co", "phai lap", "phai thong bao", "phai bao cao",
    "nghiem cam", "khong duoc", "khong con mac dinh", "toi da", "toi thieu",
    "cham nhat", "yeu cau", "bat buoc phai",
)

POLICY_PERMISSIVE_CUES = (
    ("khong can", "Đoạn nội quy ghi 'không cần' trong khi quy định pháp luật hiện hành đặt nghĩa vụ bắt buộc."),
    ("khong bat buoc", "Đoạn nội quy ghi 'không bắt buộc' có dấu hiệu trái với yêu cầu bắt buộc của quy định hiện hành."),
    ("khong yeu cau", "Đoạn nội quy ghi 'không yêu cầu' cần đối chiếu lại với nghĩa vụ bắt buộc trong luật mới."),
    ("mien", "Đoạn nội quy áp dụng miễn thủ tục/nghĩa vụ, cần đối chiếu với giới hạn pháp luật hiện hành."),
    ("toan quyen quyet dinh", "Đoạn nội quy trao 'toàn quyền quyết định' bỏ qua cấp phê duyệt theo luật hiện hành."),
    ("tu y", "Đoạn nội quy cho phép thực hiện tùy ý/không cần trình duyệt, có nguy cơ xung đột quy định bắt buộc."),
    ("bo qua buoc", "Đoạn nội quy nêu 'bỏ qua bước' quy trình bắt buộc theo quy định pháp luật mới."),
    ("loai tru hoan toan", "Điều khoản 'loại trừ hoàn toàn' trách nhiệm có nguy cơ bị vô hiệu theo Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15."),
    ("don phuong sua doi", "Điều khoản 'đơn phương sửa đổi' điều kiện không báo trước có nguy cơ vô hiệu theo Luật 19/2023/QH15."),
    ("khong bi gioi han", "Đoạn nội quy ghi 'không bị giới hạn' trong khi pháp luật hiện hành đặt mức trần bắt buộc."),
)


def detect_obligation_conflicts(law_text: str, passage_text: str) -> list[dict]:
    """Detect qualitative obligation/negation conflicts between legal mandates and policy sentences."""
    law_norm = _norm(law_text)
    if not any(cue in law_norm for cue in LAW_MANDATE_CUES):
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[\.\;\!\?])\s+|\n+", passage_text) if len(s.strip()) >= 15]
    conflicts: list[dict] = []
    seen_cues: set[str] = set()
    for sent in sentences:
        s_norm = _norm(sent)
        for cue, reason in POLICY_PERMISSIVE_CUES:
            if cue in seen_cues:
                continue
            if re.search(r"(?<!\w)" + re.escape(cue) + r"(?!\w)", s_norm):
                seen_cues.add(cue)
                conflicts.append({
                    "cue": cue,
                    "sentence": sent[:260] + ("…" if len(sent) > 260 else ""),
                    "explanation": reason,
                })
                break
    return conflicts[:3]


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").casefold())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return " ".join(s.replace("đ", "d").split())


def _canonical_num(raw: str) -> str:
    cleaned = raw.replace(".", "").replace(",", ".")
    try:
        val = float(cleaned)
        return str(int(val)) if val.is_integer() else str(val)
    except ValueError:
        return raw


def _canonical_unit(unit: str) -> str:
    u = unit.casefold().strip()
    if u in ("ngày làm việc", "ngày"):
        return "ngày"
    if u.startswith("giờ"):
        return "giờ"
    if u in ("triệu đồng", "triệu"):
        return "triệu"
    return u


def extract_quantities(text: str) -> dict[str, list[tuple[str, str]]]:
    """Return {canonical_unit: [(canonical_num, original_display), ...]}."""
    found: dict[str, list[tuple[str, str]]] = {}
    for num, unit in QTY_RE.findall(str(text or "")):
        cu = _canonical_unit(unit)
        cn = _canonical_num(num)
        display = f"{num} {unit}"
        bucket = found.setdefault(cu, [])
        if not any(x[0] == cn for x in bucket):
            bucket.append((cn, display))
    return found


def _optional_local_llm(prompt: str) -> str:
    """Optional enrichment via user-configured local LLM endpoint (e.g. Ollama)."""
    url = os.environ.get("LEGAL_REVIEW_LLM_URL", "").strip()
    if not url or not url.startswith(("http://127.0.0.1", "http://localhost")):
        return ""
    model = os.environ.get("LEGAL_REVIEW_LLM_MODEL", "qwen2.5:7b")
    try:
        payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
        req = Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        return str(data.get("response") or data.get("content") or "").strip()[:1200]
    except Exception:
        return ""


def analyze_passage_diff(change: dict, passage: dict) -> dict:
    """Compare a legal change (old vs new) against an internal policy passage."""
    old_text = str(change.get("old_text") or "")
    new_text = str(change.get("new_text") or "")
    query = str(change.get("change_query") or "")
    p_text = str(passage.get("text") or "")

    old_q = extract_quantities(old_text)
    new_q = extract_quantities(new_text)
    if not new_q:
        new_q = extract_quantities(query)
    pas_q = extract_quantities(p_text)

    findings: list[str] = []
    mismatches: list[dict] = []

    for unit, p_vals in pas_q.items():
        n_vals = new_q.get(unit, [])
        o_vals = old_q.get(unit, [])
        n_nums = {x[0] for x in n_vals}
        o_nums = {x[0] for x in o_vals}
        p_nums = {x[0] for x in p_vals}
        target_vals = [x for x in n_vals if x[0] not in o_nums]
        target_nums = {x[0] for x in target_vals}
        if not target_vals:
            continue
        if p_nums & target_nums:
            continue
        for p_num, p_disp in p_vals:
            if p_num in o_nums and (p_num not in n_nums or len(o_nums) == 1):
                target_disp = ", ".join(x[1] for x in target_vals[:2])
                msg = f"Phát hiện mốc cũ '{p_disp}' trong nội quy; quy định hiện hành nêu '{target_disp}'."
                findings.append(msg)
                mismatches.append({"unit": unit, "passage": p_disp, "expected": target_disp})

    p_norm = _norm(p_text)
    for cue, explanation in OUTDATED_CUES:
        if _norm(cue) in p_norm and explanation not in findings:
            findings.append(explanation)

    conflicts = detect_obligation_conflicts(new_text + " " + query, p_text)
    for cf in conflicts:
        msg = f"Xung đột nghĩa vụ: {cf['explanation']} (Trích: \"{cf['sentence']}\")"
        if msg not in findings:
            findings.append(msg)

    locator = str(change.get("new_locator") or "").strip()
    law_title = str(change.get("current_law_title") or "").strip()
    ref = f"{locator} ({law_title})" if locator and law_title else (locator or law_title or change.get("display_name", ""))

    if mismatches or conflicts or len(findings) >= 1:
        severity = "high" if (mismatches or len(conflicts) >= 1) else "medium"
        summary = "Phát hiện dấu hiệu lệch mốc quy định hoặc xung đột nghĩa vụ so với văn bản hiện hành."
        first_point = findings[0]
        suggested_note = f"Cần cập nhật theo {ref}: {first_point}"
        suggested_rewrite = (
            f"Đề xuất rà soát, sửa đổi điều khoản tại {passage.get('section') or 'mục này'} "
            f"để bảo đảm tuân thủ {ref}: {query or new_text[:240]}"
        )
    else:
        severity = "low"
        summary = "Chưa phát hiện lệch con số hay xung đột nghĩa vụ trực tiếp; cần đọc đối chiếu điều kiện và phạm vi áp dụng."
        findings.append(f"Đối chiếu trực tiếp đoạn nội quy với yêu cầu tại {ref}: {query or new_text[:220]}")
        suggested_note = f"Đã đối chiếu với {ref}; cần xác nhận thêm điều kiện áp dụng thực tế."
        suggested_rewrite = ""

    llm_note = ""
    if os.environ.get("LEGAL_REVIEW_LLM_URL", "").strip():
        llm_prompt = (
            "Bạn là trợ lý pháp chế. Dựa CHỈ trên văn bản sau, nêu ngắn gọn (tối đa 3 gạch đầu dòng) "
            "điểm khác biệt giữa quy định hiện hành và đoạn nội quy công ty, sau đó đề xuất 1 đoạn sửa đổi ngắn gọn, không suy diễn ngoài văn bản:\n"
            f"- Quy định hiện hành ({ref}): {new_text}\n"
            f"- Đoạn nội quy ({passage.get('title','')} / {passage.get('section','')}): {p_text}\n"
        )
        llm_note = _optional_local_llm(llm_prompt)

    return {
        "severity": severity,
        "summary": summary,
        "findings": findings[:5],
        "mismatches": mismatches,
        "conflicts": conflicts,
        "legal_reference": ref,
        "suggested_note": suggested_note[:600],
        "suggested_rewrite": suggested_rewrite[:600],
        "llm_note": llm_note,
        "mode": "local_llm_assisted" if llm_note else "rule_grounded_diff",
        "disclaimer": "Phân tích hỗ trợ đối chiếu tự động, không thay thế thẩm định của chuyên gia pháp lý.",
    }
