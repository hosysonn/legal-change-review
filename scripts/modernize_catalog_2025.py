"""Modernize the 120-topic catalog so outdated 2006-2021 laws are upgraded to latest 2024-2026 Vietnamese laws.

Verified 2024-2026 laws integrated:
- Luật 76/2025/QH15 (Sửa đổi Luật Doanh nghiệp, eff. 2025-07-01) & NĐ 168/2025/NĐ-CP (Đăng ký DN, eff. 2025-07-01)
- Luật Thuế TNDN 67/2025/QH15 (eff. 2025-10-01) & NĐ 20/2025/NĐ-CP (Giao dịch liên kết, eff. 2025-03-27)
- Luật 56/2024/QH15 (Sửa Luật Kế toán, Kiểm toán độc lập, Quản lý thuế, eff. 2025-01-01)
- Luật 57/2024/QH15 (Sửa Luật Đầu tư, Đấu thầu, PPP, eff. 2025-01-15)
- Luật 90/2025/QH15 (Sửa 8 luật Đấu thầu, Đầu tư, PPP, Thuế..., eff. 2025-07-01) & NĐ 214/2025/NĐ-CP (eff. 2025-08-04)
- Luật Dữ liệu 60/2024/QH15 (eff. 2025-07-01)
- Luật Công nghiệp công nghệ số 71/2025/QH15 (AI, tài sản số, sandbox, eff. 2026-01-01)
- Luật Việc làm 74/2025/QH15 (eff. 2026-01-01)
- Luật Quảng cáo sửa đổi 75/2025/QH15 (KOL/KOC, quảng cáo số, eff. 2026-01-01)
- Luật Chất lượng sản phẩm, hàng hóa sửa đổi 78/2025/QH15 (truy xuất nguồn gốc, eff. 2026-01-01)
- NĐ 05/2025/NĐ-CP (Sửa NĐ 08/2022 về BVMT & EPR, eff. 2025-01-06)
- NĐ 119/2025/NĐ-CP (Sửa NĐ 06/2022 về kiểm kê khí nhà kính & carbon, eff. 2025-08-01)
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CATALOG_DIR = ROOT / "data" / "legal_catalog"
CURRENT_PATH = CATALOG_DIR / "current.jsonl"
META_PATH = CATALOG_DIR / "catalog.json"

NEW_SOURCE_IDS = [
    "ldn_2025",
    "dkdn_2025",
    "thue_tndn_2025",
    "gdlk_2025",
    "ke_toan_2024",
    "dau_thau_2025",
    "dau_tu_2024",
    "du_lieu_2024",
    "cncns_2025",
    "quang_cao_2025",
    "chat_luong_2025",
    "viec_lam_2025",
    "bvmt_2025",
    "khi_nha_kinh_2025",
]

# Official government portals / legal document references
URL_LDN_2025 = "https://xaydungchinhsach.chinhphu.vn/toan-van-luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-doanh-nghiep-76-2025-qh15.htm"
URL_DKDN_2025 = "https://xaydungchinhsach.chinhphu.vn/nghi-dinh-168-2025-nd-cp-ve-dang-ky-doanh-nghiep.htm"
URL_TNDN_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-thue-thu-nhap-doanh-nghiep-67-2025-qh15.htm"
URL_GDLK_2025 = "https://xaydungchinhsach.chinhphu.vn/nghi-dinh-20-2025-nd-cp-sua-doi-nghi-dinh-132-2020-nd-cp.htm"
URL_KT_2024 = "https://xaydungchinhsach.chinhphu.vn/luat-56-2024-qh15-sua-doi-luat-chung-khoan-luat-ke-toan-luat-quan-ly-thue.htm"
URL_DT_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-90-2025-qh15-sua-doi-luat-dau-thau-luat-dau-tu.htm"
URL_ND214 = "https://xaydungchinhsach.chinhphu.vn/nghi-dinh-214-2025-nd-cp-huong-dan-luat-dau-thau.htm"
URL_L57 = "https://xaydungchinhsach.chinhphu.vn/luat-57-2024-qh15-sua-doi-luat-quy-hoach-luat-dau-tu-luat-dau-thau.htm"
URL_DL_2024 = "https://xaydungchinhsach.chinhphu.vn/toan-van-luat-du-lieu-60-2024-qh15.htm"
URL_CNCNS_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-cong-nghiep-cong-nghe-so-71-2025-qh15.htm"
URL_VL_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-viec-lam-74-2025-qh15.htm"
URL_QC_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-quang-cao-75-2025-qh15.htm"
URL_CL_2025 = "https://xaydungchinhsach.chinhphu.vn/luat-sua-doi-luat-chat-luong-san-pham-hang-hoa-78-2025-qh15.htm"
URL_BVMT_2025 = "https://xaydungchinhsach.chinhphu.vn/nghi-dinh-05-2025-nd-cp-sua-doi-nghi-dinh-08-2022-nd-cp.htm"
URL_KNK_2025 = "https://xaydungchinhsach.chinhphu.vn/nghi-dinh-119-2025-nd-cp-sua-doi-nghi-dinh-06-2022-nd-cp.htm"


# Per-ID targeted upgrades (preserves ID & domain, upgrades outdated 2006-2021 content to 2024-2026)
UPGRADES: dict[str, dict] = {
    # ---------- TAX & ACCOUNTING: upgrade 2017/2020 -> 2025 ----------
    "VN-TAX-004": {
        "effective_date": "2025-01-01",
        "current_source_id": "ke_toan_2024",
        "source_url": URL_KT_2024,
        "new_locator": "Luật Kế toán 88/2015 sửa đổi bởi Luật 56/2024/QH15 (hiệu lực 01/01/2025)",
        "current_law_title": "Luật 56/2024/QH15 sửa đổi Luật Kế toán & Luật Kiểm toán độc lập",
        "new_text": "Từ 01/01/2025, Luật 56/2024/QH15 sửa đổi Luật Kế toán cho phép đơn giản hóa nội dung chứng từ kế toán điện tử, giữ mốc lưu trữ 05 năm / 10 năm / vĩnh viễn và tăng chế tài vi phạm thời hạn lập, nộp báo cáo tài chính.",
    },
    "VN-TAX-005": {
        "effective_date": "2025-10-01",
        "current_source_id": "thue_tndn_2025",
        "source_url": URL_TNDN_2025,
        "new_locator": "Luật Thuế TNDN 67/2025/QH15 (hiệu lực 01/10/2025) & NĐ 20/2025/NĐ-CP",
        "current_law_title": "Luật Thuế TNDN 67/2025/QH15 & Nghị định 20/2025/NĐ-CP",
        "new_text": "Từ 2025, Luật Thuế TNDN 67/2025/QH15 áp dụng thuế suất ưu đãi 15% (doanh thu <= 3 tỷ) và 17% (doanh thu 3–50 tỷ), chuẩn hóa chi phí được trừ và Nghị định 20/2025/NĐ-CP sửa NĐ 132/2020 về giao dịch liên kết (khống chế lãi vay 30% EBITDA, loại trừ quan hệ liên kết vay ngân hàng độc lập).",
    },
    "VN-TAX-010": {
        "effective_date": "2025-01-01",
        "current_source_id": "ke_toan_2024",
        "source_url": URL_KT_2024,
        "new_locator": "Luật 56/2024/QH15 sửa đổi Luật Kế toán & Luật Kiểm toán độc lập (hiệu lực 01/01/2025)",
        "current_law_title": "Luật 56/2024/QH15 sửa đổi Luật Kế toán & Kiểm toán độc lập",
    },
    "VN-TAX-011": {
        "effective_date": "2025-01-01",
        "current_source_id": "ke_toan_2024",
        "source_url": URL_KT_2024,
        "new_locator": "Luật 56/2024/QH15 sửa đổi kỳ kế toán & mở rộng đối tượng kiểm toán bắt buộc (01/01/2025)",
        "current_law_title": "Luật 56/2024/QH15 sửa đổi Luật Kế toán & Kiểm toán độc lập",
        "new_text": "Từ 01/01/2025, Luật 56/2024/QH15 bổ sung doanh nghiệp có quy mô lớn (theo tiêu chí doanh thu, tổng tài sản, lao động) vào diện bắt buộc kiểm toán báo cáo tài chính hằng năm, giữ mốc nộp BCTC 90 ngày và tăng mạnh mức phạt hành chính kế toán–kiểm toán.",
    },
    "VN-TAX-012": {
        "effective_date": "2025-03-27",
        "current_source_id": "gdlk_2025",
        "source_url": URL_GDLK_2025,
        "new_locator": "Nghị định 20/2025/NĐ-CP sửa đổi Nghị định 132/2020/NĐ-CP (hiệu lực 27/03/2025)",
        "current_law_title": "Nghị định 20/2025/NĐ-CP về quản lý thuế giao dịch liên kết",
        "new_text": "Từ 27/03/2025 (áp dụng từ kỳ thuế 2024), Nghị định 20/2025/NĐ-CP sửa NĐ 132/2020: doanh nghiệp vay vốn ngân hàng không còn mặc nhiên bị coi là giao dịch liên kết nếu ngân hàng không tham gia điều hành/kiểm soát; cập nhật mẫu phụ lục kê khai và quy định chuyển chi phí lãi vay.",
    },
    "VN-TAX-013": {
        "effective_date": "2025-10-01",
        "current_source_id": "thue_tndn_2025",
        "source_url": URL_TNDN_2025,
        "new_locator": "Luật Thuế TNDN 67/2025/QH15 (hiệu lực 01/10/2025) & Luật 56/2024/QH15",
        "current_law_title": "Luật Thuế TNDN 67/2025/QH15 (Thuế nhà thầu & Nền tảng số xuyên biên giới)",
        "new_text": "Luật Thuế TNDN 67/2025/QH15 và Luật 56/2024/QH15 mở rộng nghĩa vụ kê khai, khấu trừ và nộp thuế đối với nhà cung cấp nước ngoài kinh doanh thương mại điện tử, nền tảng số không có cơ sở thường trú tại Việt Nam; doanh nghiệp mua phần mềm/dịch vụ nước ngoài phải rà soát chặt nghĩa vụ thuế nhà thầu (FCT).",
    },
    "VN-TAX-014": {
        "effective_date": "2025-10-01",
        "current_source_id": "thue_tndn_2025",
        "source_url": URL_TNDN_2025,
        "new_locator": "Điều 9 Luật Thuế TNDN 67/2025/QH15 (hiệu lực 01/10/2025)",
        "current_law_title": "Luật Thuế TNDN 67/2025/QH15 (Chi phí được trừ & Ưu đãi R&D/xanh)",
        "new_text": "Từ 01/10/2025, Luật Thuế TNDN 67/2025/QH15 bổ sung nhiều khoản chi được trừ mới (chi R&D, chuyển đổi xanh, giảm phát thải khí nhà kính), chuẩn hóa điều kiện chứng từ thanh toán không dùng tiền mặt và quy định rõ định mức phúc lợi, công tác phí trong quy chế tài chính.",
    },
    "VN-TAX-015": {
        "effective_date": "2025-01-01",
        "current_source_id": "ke_toan_2024",
        "source_url": URL_KT_2024,
        "new_locator": "Luật 56/2024/QH15 sửa đổi Luật Kế toán về chứng từ kế toán điện tử (01/01/2025)",
        "current_law_title": "Luật 56/2024/QH15 sửa đổi Luật Kế toán 88/2015",
    },

    # ---------- CORPORATE GOVERNANCE: upgrade all 15 to Luật 76/2025/QH15 & NĐ 168/2025/NĐ-CP (2025-07-01) ----------
    "VN-CORP-001": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp 59/2020 sửa đổi bởi Luật 76/2025/QH15 (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-002": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (minh bạch giao dịch bên liên quan & chủ sở hữu hưởng lợi)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-003": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (họp trực tuyến & biểu quyết điện tử)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-004": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "display_name": "Lưu giữ tài liệu quản trị & kê khai Chủ sở hữu hưởng lợi (Beneficial Owner)",
        "change_name": "Lưu giữ tài liệu quản trị và kê khai Chủ sở hữu hưởng lợi (Luật 76/2025)",
        "new_locator": "Luật 76/2025/QH15 & Nghị định 168/2025/NĐ-CP (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 76/2025/QH15 & NĐ 168/2025/NĐ-CP (Chủ sở hữu hưởng lợi)",
        "new_text": "Từ 01/07/2025, Luật 76/2025/QH15 và Nghị định 168/2025/NĐ-CP bắt buộc doanh nghiệp thu thập, cập nhật, lưu giữ tại trụ sở danh sách Chủ sở hữu hưởng lợi (cá nhân sở hữu trực tiếp/gián tiếp từ 25% vốn điều lệ hoặc có quyền chi phối) và kê khai với Cơ quan đăng ký kinh doanh cùng bộ tài liệu quản trị bắt buộc.",
        "change_query": "Rà soát quy chế lưu giữ tài liệu quản trị, sổ đăng ký cổ đông, thu thập và kê khai thông tin Chủ sở hữu hưởng lợi (Beneficial Owner >= 25% vốn) và công bố thông tin theo Luật 76/2025/QH15.",
    },
    "VN-CORP-005": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật 76/2025/QH15 (làm rõ kê khai vốn điều lệ, chống góp vốn khống, hiệu lực 01/07/2025)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
        "new_text": "Từ 01/07/2025, Luật 76/2025/QH15 bổ sung hành vi nghiêm cấm kê khai khống vốn điều lệ, không góp đủ vốn trong 90 ngày mà không đăng ký điều chỉnh giảm vốn, định giá sai tài sản góp vốn và siết chặt chuyển nhượng phần vốn góp.",
    },
    "VN-CORP-006": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (Điều 115 quyền cổ đông 5%)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-007": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (HĐQT, thành viên độc lập & Ủy ban kiểm toán)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-008": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (trách nhiệm người quản lý & công khai lợi ích)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-009": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Doanh nghiệp sửa đổi 76/2025/QH15 (chia cổ tức & giới hạn nợ trái phiếu riêng lẻ)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-010": {
        "effective_date": "2025-07-01",
        "current_source_id": "dkdn_2025",
        "source_url": URL_DKDN_2025,
        "new_locator": "Nghị định 168/2025/NĐ-CP về Đăng ký doanh nghiệp (hiệu lực 01/07/2025)",
        "current_law_title": "Nghị định 168/2025/NĐ-CP về Đăng ký doanh nghiệp",
        "new_text": "Từ 01/07/2025, Nghị định 168/2025/NĐ-CP thay thế NĐ 01/2021 quy định đăng ký thay đổi nội dung đăng ký doanh nghiệp và thông báo thay đổi Chủ sở hữu hưởng lợi trong thời hạn 10 ngày, chuẩn hóa sử dụng tài khoản định danh điện tử VNeID và chữ ký số trong hồ sơ đăng ký qua mạng.",
    },
    "VN-CORP-011": {
        "effective_date": "2025-07-01",
        "current_source_id": "dkdn_2025",
        "source_url": URL_DKDN_2025,
        "new_locator": "Nghị định 168/2025/NĐ-CP & Luật 76/2025/QH15 (tạm ngừng & giải thể doanh nghiệp)",
        "current_law_title": "Nghị định 168/2025/NĐ-CP & Luật 76/2025/QH15",
    },
    "VN-CORP-012": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "display_name": "Chào bán cổ phần & điều kiện phát hành trái phiếu riêng lẻ (Luật 76/2025)",
        "change_name": "Chào bán cổ phần và điều kiện phát hành trái phiếu riêng lẻ (Luật 76/2025)",
        "new_locator": "Luật 76/2025/QH15 sửa đổi Điều 128 Luật Doanh nghiệp (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 76/2025/QH15 (Chào bán cổ phần & Trái phiếu riêng lẻ)",
        "new_text": "Từ 01/07/2025, Luật 76/2025/QH15 quy định công ty cổ phần không phải công ty đại chúng chào bán trái phiếu riêng lẻ phải có tổng nợ phải trả (gồm giá trị trái phiếu dự kiến phát hành) không vượt quá 05 lần vốn chủ sở hữu theo báo cáo tài chính năm gần nhất được kiểm toán, cùng quy định chặt về tăng vốn và chào bán cổ phần.",
        "change_query": "Rà soát Điều lệ, quy chế huy động vốn về chào bán cổ phần, tăng vốn điều lệ và điều kiện phát hành trái phiếu riêng lẻ (trần nợ phải trả không quá 5 lần vốn chủ sở hữu) theo Luật 76/2025/QH15.",
    },
    "VN-CORP-013": {
        "effective_date": "2025-07-01",
        "current_source_id": "dkdn_2025",
        "source_url": URL_DKDN_2025,
        "new_locator": "Luật 76/2025/QH15 & Nghị định 168/2025/NĐ-CP (tổ chức lại & sáp nhập doanh nghiệp)",
        "current_law_title": "Luật 76/2025/QH15 & Nghị định 168/2025/NĐ-CP",
    },
    "VN-CORP-014": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật 76/2025/QH15 sửa đổi Luật Doanh nghiệp (HĐTV & công ty TNHH)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },
    "VN-CORP-015": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật 76/2025/QH15 sửa đổi Luật Doanh nghiệp (ĐHĐCĐ thường niên & thông báo mời họp 21 ngày)",
        "current_law_title": "Luật 76/2025/QH15 sửa đổi, bổ sung Luật Doanh nghiệp",
    },

    # ---------- DATA & CYBER: upgrade 2022 -> Luật Dữ liệu 60/2024/QH15 (2025-07-01) ----------
    "VN-DATA-004": {
        "effective_date": "2025-07-01",
        "current_source_id": "du_lieu_2024",
        "source_url": URL_DL_2024,
        "new_locator": "Luật Dữ liệu 60/2024/QH15 (hiệu lực 01/07/2025) & NĐ 53/2022/NĐ-CP",
        "current_law_title": "Luật Dữ liệu 60/2024/QH15 & Luật An ninh mạng",
        "new_text": "Từ 01/07/2025, Luật Dữ liệu 60/2024/QH15 chuẩn hóa quản trị dữ liệu, phân loại dữ liệu cốt lõi/dữ liệu quan trọng, kiểm soát chuyển dữ liệu quan trọng ra nước ngoài song hành cùng nghĩa vụ lưu trữ dữ liệu an ninh mạng tại Việt Nam tối thiểu 24 tháng theo NĐ 53/2022/NĐ-CP.",
    },
    "VN-DATA-013": {
        "effective_date": "2025-07-01",
        "current_source_id": "du_lieu_2024",
        "source_url": URL_DL_2024,
        "display_name": "Quản trị dữ liệu cốt lõi, cấp độ an toàn hệ thống & sao lưu dự phòng (Luật Dữ liệu 2024)",
        "change_name": "Quản trị dữ liệu cốt lõi và cấp độ an toàn hệ thống thông tin (Luật Dữ liệu 2024)",
        "new_locator": "Điều 14, 23, 27 Luật Dữ liệu 60/2024/QH15 (hiệu lực 01/07/2025)",
        "current_law_title": "Luật Dữ liệu 60/2024/QH15 (Quản trị & Bảo mật dữ liệu)",
        "new_text": "Từ 01/07/2025, Luật Dữ liệu 60/2024/QH15 yêu cầu tổ chức xác định rủi ro, phân loại dữ liệu (dữ liệu cốt lõi, dữ liệu quan trọng), mã hóa, sao lưu dự phòng, kiểm soát truy cập đặc quyền và đánh giá an toàn hệ thống thông tin định kỳ.",
    },

    # ---------- PROCUREMENT & INVESTMENT: upgrade 2019/2021/2024 -> Luật 57/2024, Luật 90/2025, NĐ 214/2025, Luật 75/2025 ----------
    "VN-PROC-001": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "new_locator": "Luật Đấu thầu sửa đổi 90/2025/QH15 (01/07/2025) & NĐ 214/2025/NĐ-CP (04/08/2025)",
        "current_law_title": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP hướng dẫn Luật Đấu thầu",
    },
    "VN-PROC-002": {
        "effective_date": "2025-07-01",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_DT_2025,
        "new_locator": "Luật 90/2025/QH15 sửa đổi Luật Đấu thầu (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 90/2025/QH15 sửa đổi Luật Đấu thầu",
    },
    "VN-PROC-003": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "new_locator": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP (hiệu lực 04/08/2025)",
        "current_law_title": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP",
    },
    "VN-PROC-004": {
        "effective_date": "2025-01-15",
        "current_source_id": "dau_tu_2024",
        "source_url": URL_L57,
        "new_locator": "Luật 57/2024/QH15 (15/01/2025) & Luật 90/2025/QH15 (01/07/2025) sửa đổi Luật Đầu tư",
        "current_law_title": "Luật 57/2024/QH15 & Luật 90/2025/QH15 sửa đổi Luật Đầu tư",
        "new_text": "Từ 2025, Luật 57/2024/QH15 và Luật 90/2025/QH15 bổ sung thủ tục đầu tư đặc biệt ('luồng xanh' cho dự án công nghệ cao, bán dẫn, trung tâm dữ liệu trong khu công nghiệp/khu CNC), phân cấp chấp thuận chủ trương đầu tư cho UBND cấp tỉnh và chuẩn hóa báo cáo giám sát đầu tư.",
    },
    "VN-PROC-005": {
        "effective_date": "2026-01-01",
        "current_source_id": "quang_cao_2025",
        "source_url": URL_QC_2025,
        "display_name": "Cạnh tranh lành mạnh & quảng cáo thương mại trực tuyến (Luật Quảng cáo 2025)",
        "change_name": "Cạnh tranh lành mạnh và quảng cáo thương mại (Luật 75/2025/QH15)",
        "new_locator": "Luật Quảng cáo sửa đổi 75/2025/QH15 (hiệu lực 01/01/2026) & Luật Cạnh tranh",
        "current_law_title": "Luật Quảng cáo sửa đổi 75/2025/QH15 (hiệu lực 01/01/2026)",
        "new_text": "Từ 01/01/2026, Luật Quảng cáo sửa đổi 75/2025/QH15 siết chặt quảng cáo trên mạng, nghiêm cấm quảng cáo so sánh trực tiếp sai sự thật nhằm cạnh tranh không lành mạnh, bắt buộc gắn dấu hiệu nhận biết quảng cáo, tắt quảng cáo không ở vùng cố định trong thời gian ngắn và minh bạch thông tin sản phẩm.",
    },
    "VN-PROC-006": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "new_locator": "Nghị định 214/2025/NĐ-CP (hiệu lực 04/08/2025) & Luật 90/2025/QH15",
        "current_law_title": "Nghị định 214/2025/NĐ-CP & Luật 90/2025/QH15",
    },
    "VN-PROC-007": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "new_locator": "Nghị định 214/2025/NĐ-CP (hiệu lực 04/08/2025) & Luật 90/2025/QH15",
        "current_law_title": "Nghị định 214/2025/NĐ-CP hướng dẫn Luật Đấu thầu mới",
    },
    "VN-PROC-008": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "new_locator": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP (giải quyết kiến nghị & xử lý vi phạm)",
        "current_law_title": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP",
    },
    "VN-PROC-009": {
        "effective_date": "2025-07-01",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_DT_2025,
        "new_locator": "Luật 90/2025/QH15 sửa đổi Luật Đấu thầu (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 90/2025/QH15 sửa đổi Luật Đấu thầu",
    },
    "VN-PROC-010": {
        "effective_date": "2025-01-15",
        "current_source_id": "dau_tu_2024",
        "source_url": URL_L57,
        "new_locator": "Luật 57/2024/QH15 (15/01/2025) & Luật 90/2025/QH15 sửa đổi Luật Đầu tư",
        "current_law_title": "Luật 57/2024/QH15 & Luật 90/2025/QH15 sửa đổi Luật Đầu tư",
    },
    "VN-PROC-011": {
        "effective_date": "2025-07-01",
        "current_source_id": "dau_tu_2024",
        "source_url": URL_DT_2025,
        "new_locator": "Luật 90/2025/QH15 sửa đổi Luật Đầu tư (M&A & ngành nghề tiếp cận thị trường, 01/07/2025)",
        "current_law_title": "Luật 90/2025/QH15 sửa đổi Luật Đầu tư",
    },
    "VN-PROC-012": {
        "effective_date": "2025-07-01",
        "current_source_id": "dau_tu_2024",
        "source_url": URL_DT_2025,
        "display_name": "Cơ chế tự chủ mua sắm của doanh nghiệp nhà nước & kiểm soát M&A (Luật 90/2025)",
        "change_name": "Tự chủ mua sắm doanh nghiệp và kiểm soát tập trung kinh tế M&A (Luật 90/2025)",
        "new_locator": "Luật 90/2025/QH15 (01/07/2025) & Luật Cạnh tranh (ngưỡng thông báo tập trung kinh tế)",
        "current_law_title": "Luật 90/2025/QH15 & Kiểm soát tập trung kinh tế",
        "new_text": "Từ 01/07/2025, Luật 90/2025/QH15 trao quyền tự quyết cao hơn cho doanh nghiệp nhà nước trong lựa chọn nhà thầu hoạt động sản xuất kinh doanh (không dùng vốn ngân sách) trên cơ sở công khai, minh bạch, đồng thời các thương vụ M&A đạt ngưỡng phải nộp hồ sơ thông báo tập trung kinh tế tới Ủy ban Cạnh tranh Quốc gia.",
    },
    "VN-PROC-013": {
        "effective_date": "2025-07-01",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_DT_2025,
        "display_name": "Hợp đồng PPP, đấu thầu dự án có sử dụng đất & chống thỏa thuận ấn định giá",
        "change_name": "Hợp đồng PPP và cấm thỏa thuận hạn chế cạnh tranh (Luật 90/2025)",
        "new_locator": "Luật 90/2025/QH15 sửa đổi Luật PPP & Luật Đấu thầu (hiệu lực 01/07/2025)",
        "current_law_title": "Luật 90/2025/QH15 sửa đổi Luật PPP & Đấu thầu",
        "new_text": "Từ 01/07/2025, Luật 90/2025/QH15 mở rộng lĩnh vực áp dụng đầu tư theo phương thức đối tác công tư (PPP), rút gọn quy trình lựa chọn nhà đầu tư và tiếp tục nghiêm cấm mọi thỏa thuận hạn chế cạnh tranh, ấn định giá, chia thị trường trong mua sắm và phân phối.",
    },
    "VN-PROC-014": {
        "effective_date": "2025-08-04",
        "current_source_id": "dau_thau_2025",
        "source_url": URL_ND214,
        "display_name": "Ưu đãi sản phẩm đổi mới sáng tạo, công nghệ cao & chống độc quyền trong đấu thầu",
        "change_name": "Ưu đãi công nghệ cao và chống lạm dụng vị trí thống lĩnh (NĐ 214/2025)",
        "new_locator": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP (hiệu lực 04/08/2025)",
        "current_law_title": "Luật 90/2025/QH15 & Nghị định 214/2025/NĐ-CP",
        "new_text": "Từ 04/08/2025, Nghị định 214/2025/NĐ-CP bổ sung cơ chế ưu đãi trong đấu thầu đối với doanh nghiệp khởi nghiệp sáng tạo, sản phẩm công nghệ số sản xuất trong nước, đồng thời cấm lạm dụng vị trí thống lĩnh thị trường (từ 30% thị phần) để áp đặt điều kiện độc quyền bất lợi.",
    },

    # ---------- COMMERCE & CONSUMER: replace 2 old 2006 LTM topics with Luật Quảng cáo 75/2025 & Luật Chất lượng 78/2025 (2026-01-01) ----------
    "VN-CM-012": {
        "effective_date": "2026-01-01",
        "current_source_id": "quang_cao_2025",
        "source_url": URL_QC_2025,
        "display_name": "Quảng cáo trực tuyến, trách nhiệm KOL/KOC & gỡ quảng cáo sai phạm (Luật 75/2025)",
        "change_name": "Quảng cáo trực tuyến và trách nhiệm người chuyển tải quảng cáo KOL/KOC (Luật 75/2025)",
        "group_id": "QUANG-CAO-2025",
        "old_locator": "Luật Quảng cáo 16/2012/QH13 (chưa điều chỉnh trách nhiệm KOL/KOC và quảng cáo xuyên biên giới)",
        "new_locator": "Luật Quảng cáo sửa đổi 75/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật Quảng cáo sửa đổi 75/2025/QH15 (hiệu lực 01/01/2026)",
        "old_text": "Luật Quảng cáo 2012 chưa quy định rõ trách nhiệm xác minh độ tin cậy của người có ảnh hưởng (KOL/KOC) và thời hạn gỡ bỏ quảng cáo vi phạm trên mạng xã hội.",
        "new_text": "Từ 01/01/2026, Luật Quảng cáo sửa đổi 75/2025/QH15 quy định rõ quyền và nghĩa vụ của người chuyển tải sản phẩm quảng cáo (KOL/KOC phải xác minh uy tín người quảng cáo, kiểm tra tài liệu liên quan đến sản phẩm, thông báo trước nội dung quảng cáo), đồng thời quy định chặt về quảng cáo xuyên biên giới và đại lý quảng cáo.",
        "change_query": "Rà soát quy chế truyền thông, hợp đồng đại lý quảng cáo và thuê KOL/KOC, nghĩa vụ kiểm tra hồ sơ sản phẩm, gắn nhãn quảng cáo và gỡ bỏ nội dung vi phạm theo Luật Quảng cáo sửa đổi 75/2025/QH15.",
        "review_note": "Cập nhật mẫu hợp đồng booking KOL/KOC, agency và quy trình duyệt nội dung quảng cáo số từ 01/01/2026.",
    },
    "VN-CM-013": {
        "effective_date": "2026-01-01",
        "current_source_id": "chat_luong_2025",
        "source_url": URL_CL_2025,
        "display_name": "Quản lý chất lượng hàng hóa theo rủi ro, truy xuất nguồn gốc & hộ chiếu số (Luật 78/2025)",
        "change_name": "Quản lý chất lượng sản phẩm và truy xuất nguồn gốc hàng hóa (Luật 78/2025)",
        "group_id": "CHAT-LUONG-2025",
        "old_locator": "Luật Chất lượng sản phẩm, hàng hóa 05/2007/QH12",
        "new_locator": "Luật Chất lượng sản phẩm, hàng hóa sửa đổi 78/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật Chất lượng sản phẩm, hàng hóa sửa đổi 78/2025/QH15 (hiệu lực 01/01/2026)",
        "old_text": "Luật 2007 phân loại hàng hóa nhóm 1/nhóm 2 và chưa quy định khung pháp lý về hộ chiếu số sản phẩm, nhãn điện tử và truy xuất nguồn gốc trên thương mại điện tử.",
        "new_text": "Từ 01/01/2026, Luật 78/2025/QH15 chuyển sang quản lý chất lượng hàng hóa theo 03 mức độ rủi ro (thấp, trung bình, cao), công nhận nhãn điện tử, hộ chiếu số sản phẩm (Digital Product Passport) và bắt buộc công khai thông tin chất lượng, truy xuất nguồn gốc khi bán hàng trên nền tảng số.",
        "change_query": "Rà soát quy trình kiểm tra chất lượng hàng hóa, công bố tiêu chuẩn áp dụng, nhãn điện tử, truy xuất nguồn gốc sản phẩm và xử lý khiếu nại chất lượng theo Luật 78/2025/QH15.",
        "review_note": "Kiểm tra nhãn hàng hóa, mã QR truy xuất nguồn gốc và hồ sơ công bố hợp quy trước khi bán trên sàn TMĐT.",
    },

    # ---------- IP & CONTRACT: replace 4 old 2017 Civil Code topics with Luật Công nghiệp công nghệ số 71/2025/QH15 (2026-01-01) ----------
    "VN-IP-009": {
        "effective_date": "2026-01-01",
        "current_source_id": "cncns_2025",
        "source_url": URL_CNCNS_2025,
        "display_name": "Quản trị Trí tuệ nhân tạo (AI), phân loại rủi ro & gắn nhãn nội dung AI (Luật 71/2025)",
        "change_name": "Quản trị hệ thống AI theo rủi ro và gắn nhãn nội dung tạo bởi AI (Luật 71/2025)",
        "group_id": "CNCNS-2025",
        "old_locator": "Chưa có đạo luật riêng điều chỉnh quản trị hệ thống AI và gắn nhãn nội dung AI",
        "new_locator": "Luật Công nghiệp công nghệ số 71/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật Công nghiệp công nghệ số 71/2025/QH15 (Quản trị AI)",
        "old_text": "Trước năm 2026, doanh nghiệp triển khai công cụ AI nội bộ hoặc tạo nội dung bằng AI chưa có quy định luật định về phân loại mức độ rủi ro và nghĩa vụ gắn nhãn nhận diện.",
        "new_text": "Từ 01/01/2026, Luật Công nghiệp công nghệ số 71/2025/QH15 lần đầu thiết lập khung pháp lý quản trị Trí tuệ nhân tạo theo mức độ rủi ro (hệ thống AI rủi ro cao, tác động lớn phải kiểm soát minh bạch và đánh giá an toàn) và yêu cầu gắn dấu hiệu nhận diện đối với sản phẩm công nghệ số tạo bởi AI.",
        "change_query": "Rà soát chính sách sử dụng Trí tuệ nhân tạo (AI) trong doanh nghiệp, phân loại hệ thống AI rủi ro cao, gắn nhãn nội dung tạo bởi AI và điều khoản hợp đồng phần mềm AI theo Luật 71/2025/QH15.",
        "review_note": "Xây dựng quy chế sử dụng AI nội bộ (AI Acceptable Use Policy) để kiểm soát rò rỉ bí mật kinh doanh và gắn nhãn đầu ra AI.",
    },
    "VN-IP-010": {
        "effective_date": "2026-01-01",
        "current_source_id": "cncns_2025",
        "source_url": URL_CNCNS_2025,
        "display_name": "Khung pháp lý tài sản số, tài sản ảo & tài sản mã hóa (Luật 71/2025)",
        "change_name": "Quản lý tài sản số, tài sản ảo và tài sản mã hóa (Luật 71/2025)",
        "group_id": "CNCNS-2025",
        "old_locator": "Bộ luật Dân sự 2015 (chưa định danh pháp lý rõ tài sản số và tài sản mã hóa)",
        "new_locator": "Luật Công nghiệp công nghệ số 71/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật Công nghiệp công nghệ số 71/2025/QH15 (Tài sản số)",
        "old_text": "Trước 01/01/2026, tài sản số, tài sản ảo trong môi trường điện tử chưa được luật hóa rõ khái niệm và nguyên tắc xác lập quyền sở hữu, phòng chống rửa tiền.",
        "new_text": "Từ 01/01/2026, Luật Công nghiệp công nghệ số 71/2025/QH15 chính thức định danh tài sản số (gồm tài sản ảo trên môi trường điện tử và tài sản mã hóa), xác lập quyền tài sản theo Bộ luật Dân sự và yêu cầu tuân thủ chặt phòng chống rửa tiền, an toàn mạng khi phát hành, lưu ký hoặc giao dịch tài sản số.",
        "change_query": "Rà soát quy chế quản trị tài sản công nghệ, sở hữu tài sản số/tài sản mã hóa, điều khoản thanh toán hợp đồng số và tuân thủ phòng chống rửa tiền theo Luật 71/2025/QH15.",
        "review_note": "Kiểm tra phân biệt tài sản số với phương tiện thanh toán hợp pháp theo quy định Ngân hàng Nhà nước.",
    },
    "VN-IP-011": {
        "effective_date": "2026-01-01",
        "current_source_id": "cncns_2025",
        "source_url": URL_CNCNS_2025,
        "display_name": "Cơ chế thử nghiệm có kiểm soát (Sandbox) công nghệ số & hợp đồng công nghệ",
        "change_name": "Cơ chế thử nghiệm có kiểm soát Sandbox công nghệ số (Luật 71/2025)",
        "group_id": "CNCNS-2025",
        "old_locator": "Chưa có cơ chế thử nghiệm có kiểm soát (Sandbox) cấp luật cho sản phẩm công nghệ số",
        "new_locator": "Luật Công nghiệp công nghệ số 71/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật Công nghiệp công nghệ số 71/2025/QH15 (Sandbox & Hợp đồng công nghệ)",
        "old_text": "Doanh nghiệp triển khai mô hình công nghệ mới chưa có quy định pháp luật điều chỉnh trước đây thường gặp vướng mắc về trách nhiệm pháp lý và bảo đảm thực hiện hợp đồng thử nghiệm.",
        "new_text": "Từ 01/01/2026, Luật Công nghiệp công nghệ số 71/2025/QH15 quy định cơ chế thử nghiệm có kiểm soát (Sandbox) cho sản phẩm, dịch vụ ứng dụng công nghệ số mới, kèm điều kiện bảo vệ quyền lợi người tham gia, giới hạn phạm vi/thời gian thử nghiệm và nghĩa vụ báo cáo rủi ro.",
        "change_query": "Rà soát quy trình thử nghiệm sản phẩm công nghệ mới (Sandbox), hợp đồng hợp tác R&D, đặt cọc/bảo đảm nghĩa vụ và cơ chế bảo vệ người dùng thử nghiệm theo Luật 71/2025/QH15.",
        "review_note": "Kiểm tra điều kiện đăng ký cơ chế thử nghiệm có kiểm soát khi triển khai dịch vụ công nghệ mới.",
    },
    "VN-IP-012": {
        "effective_date": "2026-01-01",
        "current_source_id": "cncns_2025",
        "source_url": URL_CNCNS_2025,
        "display_name": "Sở hữu dữ liệu, khai thác sản phẩm công nghệ số & giải quyết tranh chấp số",
        "change_name": "Quyền tài sản đối với dữ liệu và hợp đồng sản phẩm công nghệ số (Luật 71/2025 & 60/2024)",
        "group_id": "CNCNS-2025",
        "old_locator": "Hợp đồng gia công phần mềm/dữ liệu cũ thiếu điều khoản quyền đối với tập dữ liệu huấn luyện",
        "new_locator": "Luật Công nghiệp công nghệ số 71/2025/QH15 (01/01/2026) & Luật Dữ liệu 60/2024/QH15",
        "current_law_title": "Luật 71/2025/QH15 & Luật Dữ liệu 60/2024/QH15",
        "old_text": "Nhiều mẫu hợp đồng CNTT cũ chỉ quy định bản quyền mã nguồn mà bỏ trống quyền sở hữu, quyền khai thác thương mại tập dữ liệu và thời hiệu đối chiếu tranh chấp dịch vụ số.",
        "new_text": "Từ 2025–2026, Luật Dữ liệu 60/2024/QH15 và Luật Công nghiệp công nghệ số 71/2025/QH15 xác lập rõ quyền đối với dữ liệu số, sản phẩm/dịch vụ trung gian dữ liệu và yêu cầu quy định rành mạch quyền sở hữu dữ liệu, SLA, đối chiếu công nợ và thời hiệu giải quyết tranh chấp trong hợp đồng công nghệ.",
        "change_query": "Rà soát mẫu hợp đồng gia công phần mềm, cung cấp dịch vụ số, quyền sở hữu tập dữ liệu, đối chiếu công nợ và thời hiệu khởi kiện tranh chấp hợp đồng theo Luật 71/2025/QH15 và Luật 60/2024/QH15.",
        "review_note": "Bổ sung điều khoản phân định rõ quyền sở hữu dữ liệu huấn luyện (training data) và đầu ra hệ thống trong hợp đồng IT.",
    },

    # ---------- SAFETY, FIRE & ENVIRONMENT: upgrade 2016/2019/2022 -> 2025-2026 ----------
    "VN-SE-001": {
        "effective_date": "2026-01-01",
        "current_source_id": "viec_lam_2025",
        "source_url": URL_VL_2025,
        "new_locator": "Luật ATVSLĐ 84/2015 & Luật Việc làm 74/2025/QH15 (hiệu lực 01/01/2026)",
        "current_law_title": "Luật ATVSLĐ 84/2015 & Luật Việc làm 74/2025/QH15",
        "new_text": "Từ 01/01/2026, Luật Việc làm 74/2025/QH15 đồng bộ đăng ký lao động số và mở rộng đối tượng tham gia bảo hiểm thất nghiệp, kết hợp yêu cầu bắt buộc về huấn luyện an toàn vệ sinh lao động 6 nhóm và khám sức khỏe định kỳ tối thiểu 01 lần/năm.",
    },
    "VN-SE-003": {
        "effective_date": "2025-01-06",
        "current_source_id": "bvmt_2025",
        "source_url": URL_BVMT_2025,
        "new_locator": "Luật BVMT 72/2020 & Nghị định 05/2025/NĐ-CP (hiệu lực 06/01/2025)",
        "current_law_title": "Luật BVMT 72/2020 & Nghị định 05/2025/NĐ-CP",
    },
    "VN-SE-004": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật Phòng chống tham nhũng 36/2018 & Luật Doanh nghiệp sửa đổi 76/2025/QH15 (01/07/2025)",
        "current_law_title": "Luật PCTN 36/2018 & Luật 76/2025/QH15 (Minh bạch chủ sở hữu hưởng lợi)",
    },
    "VN-SE-005": {
        "effective_date": "2026-01-01",
        "current_source_id": "viec_lam_2025",
        "source_url": URL_VL_2025,
        "display_name": "Bảo hiểm thất nghiệp, đăng ký lao động số & tai nạn lao động (Luật Việc làm 74/2025)",
        "change_name": "Bảo hiểm thất nghiệp mới, đăng ký lao động và an toàn lao động (Luật 74/2025)",
        "new_locator": "Luật Việc làm 74/2025/QH15 (hiệu lực 01/01/2026) & Luật ATVSLĐ 84/2015",
        "current_law_title": "Luật Việc làm 74/2025/QH15 (hiệu lực 01/01/2026)",
        "new_text": "Từ 01/01/2026, Luật Việc làm 74/2025/QH15 mở rộng diện tham gia BHTN bắt buộc (gồm hợp đồng từ đủ 01 tháng và người làm việc không trọn thời gian đạt ngưỡng lương BHXH), triển khai cơ sở dữ liệu đăng ký lao động số, đồng thời duy trì chặt quy trình khai báo, điều tra và bồi thường tai nạn lao động.",
        "change_query": "Rà soát quy chế nhân sự–an toàn về mở rộng bảo hiểm thất nghiệp (hợp đồng từ 1 tháng), đăng ký lao động số và quy trình khai báo, bồi thường tai nạn lao động theo Luật Việc làm 74/2025/QH15.",
    },
    "VN-SE-006": {
        "effective_date": "2026-01-01",
        "current_source_id": "chat_luong_2025",
        "source_url": URL_CL_2025,
        "new_locator": "Luật Chất lượng sản phẩm, hàng hóa sửa đổi 78/2025/QH15 (01/01/2026) & Luật ATVSLĐ",
        "current_law_title": "Luật 78/2025/QH15 & Luật ATVSLĐ (Kiểm định an toàn thiết bị)",
        "new_text": "Từ 01/01/2026, Luật 78/2025/QH15 tăng cường kiểm soát thiết bị, hàng hóa có mức độ rủi ro cao (chứng nhận hợp quy, đánh giá sự phù hợp), kết hợp kiểm định an toàn định kỳ thang máy, xe nâng, thiết bị áp lực và quan trắc môi trường lao động hằng năm.",
    },
    "VN-SE-009": {
        "effective_date": "2025-01-06",
        "current_source_id": "bvmt_2025",
        "source_url": URL_BVMT_2025,
        "new_locator": "Nghị định 05/2025/NĐ-CP sửa đổi NĐ 08/2022 về Giấy phép môi trường (hiệu lực 06/01/2025)",
        "current_law_title": "Nghị định 05/2025/NĐ-CP sửa đổi NĐ 08/2022 (Luật BVMT)",
        "new_text": "Từ 06/01/2025, Nghị định 05/2025/NĐ-CP sửa đổi tiêu chí phân loại dự án môi trường, rút ngắn thủ tục cấp/điều chỉnh Giấy phép môi trường, làm rõ trường hợp được miễn Đăng ký môi trường và cập nhật quy định quan trắc tự động nước thải, khí thải.",
    },
    "VN-SE-010": {
        "effective_date": "2025-01-06",
        "current_source_id": "bvmt_2025",
        "source_url": URL_BVMT_2025,
        "new_locator": "Nghị định 05/2025/NĐ-CP sửa đổi cơ chế EPR tái chế bao bì & sản phẩm (06/01/2025)",
        "current_law_title": "Nghị định 05/2025/NĐ-CP (Cơ chế EPR 2025)",
        "new_text": "Từ 06/01/2025, Nghị định 05/2025/NĐ-CP điều chỉnh chi tiết đối tượng miễn trừ, quy trình kê khai và thực hiện trách nhiệm mở rộng của nhà sản xuất, nhập khẩu (EPR) đối với bao bì, pin, dầu nhớt và sản phẩm điện–điện tử áp dụng từ 2025.",
    },
    "VN-SE-011": {
        "effective_date": "2025-08-01",
        "current_source_id": "khi_nha_kinh_2025",
        "source_url": URL_KNK_2025,
        "new_locator": "Nghị định 119/2025/NĐ-CP sửa đổi NĐ 06/2022 về khí nhà kính & thị trường carbon (01/08/2025)",
        "current_law_title": "Nghị định 119/2025/NĐ-CP (Kiểm kê khí nhà kính & Thị trường carbon)",
        "new_text": "Từ 01/08/2025, Nghị định 119/2025/NĐ-CP sửa đổi NĐ 06/2022 quy định lộ trình phân bổ hạn ngạch phát thải khí nhà kính giai đoạn 2025–2026, chuẩn hóa báo cáo kiểm kê khí nhà kính cấp cơ sở, thẩm định phát thải và vận hành thí điểm sàn giao dịch carbon tại Việt Nam.",
    },
    "VN-SE-012": {
        "effective_date": "2025-07-01",
        "current_source_id": "ldn_2025",
        "source_url": URL_LDN_2025,
        "new_locator": "Luật 76/2025/QH15 (AML & Chủ sở hữu hưởng lợi, 01/07/2025) & Luật PCTN 36/2018",
        "current_law_title": "Luật 76/2025/QH15 & Luật Phòng chống tham nhũng (Kiểm soát nội bộ & Tố cáo)",
    },
}


def main() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8-sig"))
    source_ids = list(meta.get("source_ids", []))
    for sid in NEW_SOURCE_IDS:
        if sid not in source_ids:
            source_ids.append(sid)
    meta["source_ids"] = source_ids
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = [
        json.loads(line)
        for line in CURRENT_PATH.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    updated_count = 0
    for row in rows:
        patch = UPGRADES.get(row["id"])
        if patch:
            row.update(patch)
            updated_count += 1

    CURRENT_PATH.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )

    by_yr = Counter(r["effective_date"][:4] for r in rows)
    recent_2023_2026 = sum(cnt for yr, cnt in by_yr.items() if int(yr) >= 2023)
    recent_2024_2026 = sum(cnt for yr, cnt in by_yr.items() if int(yr) >= 2024)
    print(f"Modernized {updated_count} topics across 7 non-labor domains (total={len(rows)}).")
    print("Effective year distribution:", sorted(by_yr.items()))
    print(f"Topics effective 2024-2026: {recent_2024_2026}/{len(rows)} ({recent_2024_2026/len(rows)*100:.1f}%)")
    print(f"Topics effective 2023-2026: {recent_2023_2026}/{len(rows)} ({recent_2023_2026/len(rows)*100:.1f}%)")


if __name__ == "__main__":
    main()
