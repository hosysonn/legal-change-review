"""Expand the 7 non-labor domains to create a balanced 120-topic / 8-domain catalog.

Distribution (total = 120):
- labor (Lao động & Nhân sự): 25 (unchanged)
- tax_accounting (Thuế, Kế toán & Hóa đơn): 15 (+10)
- corporate (Doanh nghiệp & Quản trị): 15 (+10)
- data_cyber (Dữ liệu & An toàn thông tin): 14 (+10)
- procurement_investment (Đấu thầu, Mua sắm & Đầu tư): 14 (+9)
- commerce_consumer (Thương mại & Người tiêu dùng): 13 (+9)
- ip_contract (Sở hữu trí tuệ & Hợp đồng): 12 (+8)
- safety_env (ATVSLĐ, PCCC & Môi trường): 12 (+8)
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.catalog import apply_to_dataset

CATALOG_DIR = ROOT / "data" / "legal_catalog"
CURRENT_PATH = CATALOG_DIR / "current.jsonl"
META_PATH = CATALOG_DIR / "catalog.json"

# Source URL templates matching existing official source_ids in catalog.json
SRC = {
    "thue_hddt_2025": ("https://vanban.chinhphu.vn/?docid=201373&pageid=27160", "https://vanban.chinhphu.vn/?docid=213191&pageid=27160", "2025-06-01", "Nghị định 70/2025/NĐ-CP sửa đổi Nghị định 123/2020/NĐ-CP"),
    "thue_gtgt_2024": ("https://vanban.chinhphu.vn/?docid=70360&pageid=27160", "https://vanban.chinhphu.vn/?docid=212266&pageid=27160", "2025-07-01", "Luật Thuế giá trị gia tăng 48/2024/QH15"),
    "ke_toan_2015": ("https://vanban.chinhphu.vn/?docid=14974&pageid=27160", "https://vanban.chinhphu.vn/?docid=183079&pageid=27160", "2017-01-01", "Luật Kế toán 88/2015/QH13"),
    "thue_tndn_2020": ("https://vanban.chinhphu.vn/?docid=188687&pageid=27160", "https://vanban.chinhphu.vn/?docid=201465&pageid=27160", "2020-12-20", "Nghị định 132/2020/NĐ-CP & pháp luật Thuế TNDN"),
    "ldn_2020": ("https://vanban.chinhphu.vn/?docid=178116&pageid=27160", "https://vanban.chinhphu.vn/?docid=200422&pageid=27160", "2021-01-01", "Luật Doanh nghiệp 59/2020/QH14"),
    "du_lieu_ca_nhan_2025": ("https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-13-2023-nd-cp-bao-ve-du-lieu-ca-nhan-119230516104357809.htm", "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/7/91qh.signed.pdf", "2026-01-01", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15"),
    "gddt_2023": ("https://vanban.chinhphu.vn/?docid=15100&pageid=27160", "https://vanban.chinhphu.vn/?docid=208420&pageid=27160", "2024-07-01", "Luật Giao dịch điện tử 20/2023/QH15"),
    "anm_2022": ("https://vanban.chinhphu.vn/?docid=194127&pageid=27160", "https://vanban.chinhphu.vn/?docid=206328&pageid=27160", "2022-10-01", "Luật An ninh mạng 24/2018/QH14 & Nghị định 53/2022/NĐ-CP"),
    "dau_thau_2023": ("https://vanban.chinhphu.vn/?docid=171357&pageid=27160", "https://vanban.chinhphu.vn/?docid=208416&pageid=27160", "2024-01-01", "Luật Đấu thầu 22/2023/QH15 & Nghị định 24/2024/NĐ-CP"),
    "dau_tu_2020": ("https://vanban.chinhphu.vn/?docid=178115&pageid=27160", "https://vanban.chinhphu.vn/?docid=200421&pageid=27160", "2021-01-01", "Luật Đầu tư 61/2020/QH14"),
    "canh_tranh_2018": ("https://vanban.chinhphu.vn/?docid=14939&pageid=27160", "https://vanban.chinhphu.vn/?docid=194126&pageid=27160", "2019-07-01", "Luật Cạnh tranh 23/2018/QH14"),
    "bvntd_2023": ("https://vanban.chinhphu.vn/?docid=98541&pageid=27160", "https://vanban.chinhphu.vn/?docid=208415&pageid=27160", "2024-07-01", "Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15"),
    "khuyen_mai_2024": ("https://vanban.chinhphu.vn/?docid=193769&pageid=27160", "https://vanban.chinhphu.vn/?docid=211567&pageid=27160", "2024-12-01", "Nghị định 128/2024/NĐ-CP sửa đổi Nghị định 81/2018/NĐ-CP"),
    "shtt_2022": ("https://vanban.chinhphu.vn/?docid=15106&pageid=27160", "https://vanban.chinhphu.vn/?docid=206205&pageid=27160", "2023-01-01", "Luật Sở hữu trí tuệ sửa đổi 07/2022/QH15"),
    "ltm_2005": ("https://vanban.chinhphu.vn/?docid=183188&pageid=27160", "https://vanban.chinhphu.vn/?docid=14957&pageid=27160", "2006-01-01", "Luật Thương mại 36/2005/QH11"),
    "blds_2015": ("https://vanban.chinhphu.vn/?docid=14957&pageid=27160", "https://vanban.chinhphu.vn/?docid=183188&pageid=27160", "2017-01-01", "Bộ luật Dân sự 91/2015/QH13"),
    "atvsld_2015": ("https://vanban.chinhphu.vn/?docid=163542&pageid=27160", "https://vanban.chinhphu.vn/?docid=180604&pageid=27160", "2016-07-01", "Luật An toàn, vệ sinh lao động 84/2015/QH13"),
    "pccc_2024": ("https://vanban.chinhphu.vn/?docid=171353&pageid=27160", "https://vanban.chinhphu.vn/?docid=212268&pageid=27160", "2025-07-01", "Luật Phòng cháy, chữa cháy và cứu nạn, cứu hộ 55/2024/QH15"),
    "bvmt_2020": ("https://vanban.chinhphu.vn/?docid=175083&pageid=27160", "https://vanban.chinhphu.vn/?docid=202613&pageid=27160", "2022-01-01", "Luật Bảo vệ môi trường 72/2020/QH15"),
    "pctn_2018": ("https://vanban.chinhphu.vn/?docid=15109&pageid=27160", "https://vanban.chinhphu.vn/?docid=195645&pageid=27160", "2019-07-01", "Luật Phòng, chống tham nhũng 36/2018/QH14"),
}


def make_topic(
    cid: str,
    domain: str,
    domain_label: str,
    display_name: str,
    group_id: str,
    source_id: str,
    old_locator: str,
    new_locator: str,
    old_text: str,
    new_text: str,
    change_query: str,
    review_note: str,
) -> dict:
    old_url, new_url, eff_date, law_title = SRC[source_id]
    return {
        "id": cid,
        "domain": domain,
        "domain_label": domain_label,
        "change_name": display_name,
        "display_name": display_name,
        "group_id": group_id,
        "split": "pilot",
        "synthetic": False,
        "old_locator": old_locator,
        "new_locator": new_locator,
        "old_text": old_text,
        "new_text": new_text,
        "change_query": change_query,
        "old_source_url": old_url,
        "source_url": new_url,
        "effective_date": eff_date,
        "current_law_title": f"{law_title} ({new_locator})",
        "current_source_id": source_id,
        "checked_on": "2026-12-06",
        "catalog_version": "2026.12.06",
        "legal_status": "in_force_as_checked",
        "text_kind": "source_based_summary",
        "verification_status": "official_source_checked_not_independently_legally_reviewed",
        "review_status": "assistant_checked_pending_independent_review",
        "review_note": review_note,
        "query_origin": "assistant_source_based_summary",
    }


NEW_TOPICS: list[dict] = [
    # ================= 1. TAX & ACCOUNTING (+10 -> 15) =================
    make_topic(
        "VN-TAX-006", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Hóa đơn điện tử từ máy tính tiền kết nối cơ quan thuế",
        "THUE-HDDT-2025", "thue_hddt_2025",
        "Điều 11 Nghị định 123/2020/NĐ-CP", "Điều 11 Nghị định 123/2020 (sửa đổi bởi NĐ 70/2025)",
        "Hóa đơn khởi tạo từ máy tính tiền trước đây áp dụng khuyến khích ở phạm vi hẹp cho bán lẻ trực tiếp.",
        "Từ 01/06/2025, Nghị định 70/2025 mở rộng bắt buộc áp dụng hóa đơn điện tử khởi tạo từ máy tính tiền kết nối chuyển dữ liệu điện tử với cơ quan thuế đối với doanh nghiệp bán lẻ, ăn uống, khách sạn, vận tải hành khách đạt ngưỡng quy định.",
        "Rà soát quy trình bán lẻ tại quầy, xuất hóa đơn từ máy tính tiền POS, kết nối dữ liệu thuế và đối chiếu doanh thu cuối ngày.",
        "Kiểm tra hệ thống POS và quy trình xuất hóa đơn bán lẻ trực tiếp cho khách hàng cá nhân.",
    ),
    make_topic(
        "VN-TAX-007", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Xử lý hóa đơn điện tử lập sai: điều chỉnh & thay thế",
        "THUE-HDDT-2025", "thue_hddt_2025",
        "Điều 19 Nghị định 123/2020/NĐ-CP", "Điều 19 sửa đổi tại Nghị định 70/2025/NĐ-CP",
        "Quy định cũ cho phép hủy hóa đơn điện tử đã cấp mã chưa gửi người mua trong nhiều tình huống lập sai.",
        "Nghị định 70/2025 chuẩn hóa cơ chế xử lý hóa đơn lập sai theo hướng lập hóa đơn điều chỉnh hoặc thay thế kèm văn bản thỏa thuận giữa người bán và người mua, hạn chế hủy hóa đơn tùy tiện.",
        "Rà soát quy trình kế toán xử lý hóa đơn lập sai mã số thuế, sai số tiền, lập biên bản thỏa thuận và phát hành hóa đơn điều chỉnh hoặc thay thế.",
        "Đối chiếu biểu mẫu biên bản điều chỉnh hóa đơn và phân quyền kế toán viên trên phần mềm HĐĐT.",
    ),
    make_topic(
        "VN-TAX-008", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Hoàn thuế GTGT cho dự án đầu tư và hàng hóa xuất khẩu",
        "THUE-GTGT-2025", "thue_gtgt_2024",
        "Điều 13 Luật Thuế GTGT 13/2008/QH12", "Điều 15 Luật Thuế GTGT 48/2024/QH15",
        "Luật cũ chưa bổ sung trường hợp hoàn thuế cho cơ sở kinh doanh chỉ sản xuất hàng hóa, cung ứng dịch vụ chịu thuế suất 5%.",
        "Từ 01/07/2025, Điều 15 Luật Thuế GTGT 48/2024/QH15 bổ sung diện hoàn thuế GTGT đối với doanh nghiệp chỉ cung ứng hàng hóa, dịch vụ chịu thuế suất 5% có số thuế đầu vào chưa khấu trừ hết từ 300 triệu đồng trở lên sau 12 tháng hoặc 4 quý.",
        "Rà soát quy trình lập hồ sơ hoàn thuế GTGT, điều kiện hoàn thuế xuất khẩu, dự án đầu tư và ngưỡng 300 triệu đồng thuế đầu vào chưa khấu trừ.",
        "Kiểm tra điều kiện bộ hồ sơ chứng từ xuất khẩu và tờ khai hải quan trước khi đề nghị hoàn thuế.",
    ),
    make_topic(
        "VN-TAX-009", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Thuế suất GTGT 0% đối với dịch vụ xuất khẩu & tiêu dùng ngoài Việt Nam",
        "THUE-GTGT-2025", "thue_gtgt_2024",
        "Điều 8 Luật Thuế GTGT 13/2008/QH12", "Điều 9 Luật Thuế GTGT 48/2024/QH15",
        "Phạm vi dịch vụ xuất khẩu hưởng thuế suất 0% trước đây còn phát sinh tranh chấp về tiêu chí tiêu dùng ngoài Việt Nam.",
        "Điều 9 Luật Thuế GTGT 48/2024/QH15 làm rõ nhóm hàng hóa, dịch vụ xuất khẩu áp dụng thuế suất 0% (dịch vụ cung cấp trực tiếp cho tổ chức, cá nhân ở nước ngoài và tiêu dùng ngoài Việt Nam) cùng danh mục dịch vụ không được áp dụng 0%.",
        "Rà soát hợp đồng cung cấp dịch vụ cho khách hàng nước ngoài, điều kiện áp dụng thuế suất GTGT 0% và hồ sơ chứng minh tiêu dùng ngoài Việt Nam.",
        "Cần rà soát riêng hợp đồng phần mềm, tư vấn và dịch vụ số bán cho đối tác nước ngoài.",
    ),
    make_topic(
        "VN-TAX-010", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Tiêu chuẩn bổ nhiệm Kế toán trưởng và phân quyền ký chứng từ",
        "KE-TOAN-2015", "ke_toan_2015",
        "Điều 53 Luật Kế toán 03/2003/QH11", "Điều 54, 55 Luật Kế toán 88/2015/QH13",
        "Nhiều quy chế tài chính cũ cho phép gộp vai trò thủ quỹ với kế toán hoặc thiếu quy định tiêu chuẩn Kế toán trưởng.",
        "Điều 54 và Điều 55 Luật Kế toán 2015 quy định tiêu chuẩn bắt buộc của Kế toán trưởng (chứng chỉ bồi dưỡng kế toán trưởng, kinh nghiệm công tác), trách nhiệm kiểm soát chi và cấm người có liên quan của người quản lý làm kế toán trưởng tại công ty đại chúng/nhà nước.",
        "Rà soát quy chế tài chính kế toán về tiêu chuẩn Kế toán trưởng, phân tách nhiệm vụ giữa thủ quỹ và kế toán, thẩm quyền ký duyệt chứng từ chi.",
        "Kiểm tra nguyên tắc bất kiêm nhiệm giữa người duyệt chi, kế toán ghi sổ và thủ quỹ.",
    ),
    make_topic(
        "VN-TAX-011", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Kiểm kê tài sản định kỳ và lập báo cáo tài chính năm",
        "KE-TOAN-2015", "ke_toan_2015",
        "Điều 39 Luật Kế toán 03/2003/QH11", "Điều 29, 40 Luật Kế toán 88/2015/QH13",
        "Một số quy chế nội bộ chưa quy định thời điểm khóa sổ, thành lập hội đồng kiểm kê và thời hạn nộp báo cáo tài chính 90 ngày.",
        "Điều 29 và Điều 40 Luật Kế toán 2015 bắt buộc kiểm kê tài sản vào cuối kỳ kế toán năm (và khi chia tách, sáp nhập, giải thể), lập báo cáo tài chính năm nộp trong thời hạn 90 ngày kể từ ngày kết thúc kỳ kế toán năm.",
        "Rà soát quy chế kiểm kê tài sản cố định, hàng tồn kho, xử lý chênh lệch kiểm kê và thời hạn lập, nộp báo cáo tài chính năm 90 ngày.",
        "Đối chiếu nghĩa vụ kiểm toán độc lập bắt buộc nếu doanh nghiệp thuộc diện FDI hoặc công ty đại chúng.",
    ),
    make_topic(
        "VN-TAX-012", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Lập hồ sơ xác định giá giao dịch liên kết (Transfer Pricing)",
        "THUE-TNDN-2020", "thue_tndn_2020",
        "Nghị định 20/2017/NĐ-CP", "Điều 18, 19 Nghị định 132/2020/NĐ-CP",
        "Doanh nghiệp có giao dịch với công ty mẹ hoặc công ty cùng tập đoàn thường bỏ sót phụ lục kê khai và bộ hồ sơ 3 tầng.",
        "Nghị định 132/2020/NĐ-CP yêu cầu doanh nghiệp có giao dịch liên kết lập và lưu giữ Hồ sơ quốc gia, Hồ sơ toàn cầu và Báo cáo lợi nhuận liên quốc gia trước thời điểm quyết toán thuế TNDN (trừ trường hợp được miễn theo ngưỡng doanh thu dưới 50 tỷ và tổng giao dịch liên kết dưới 30 tỷ đồng).",
        "Rà soát quy chế giá chuyển nhượng, hợp đồng dịch vụ nội bộ tập đoàn, kê khai phụ lục giao dịch liên kết và lưu giữ hồ sơ xác định giá thị trường.",
        "Kiểm tra ngưỡng miễn lập hồ sơ giao dịch liên kết tại Điều 19 Nghị định 132/2020/NĐ-CP.",
    ),
    make_topic(
        "VN-TAX-013", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Nghĩa vụ khấu trừ & kê khai thuế nhà thầu nước ngoài (FCT)",
        "THUE-TNDN-2020", "thue_tndn_2020",
        "Hợp đồng mua phần mềm/dịch vụ nước ngoài chưa tách nghĩa vụ thuế", "Luật Thuế TNDN, Luật Thuế GTGT 48/2024 & quy định Thuế nhà thầu",
        "Nhiều hợp đồng mua bản quyền phần mềm, quảng cáo trực tuyến hoặc dịch vụ tư vấn từ nhà cung cấp nước ngoài không ghi rõ giá Net/Gross và nghĩa vụ khấu trừ thuế nhà thầu.",
        "Doanh nghiệp Việt Nam chi trả thu nhập cho tổ chức, cá nhân nước ngoài cung cấp dịch vụ, bản quyền phần mềm hoặc quảng cáo trực tuyến có nghĩa vụ khấu trừ, kê khai và nộp thay thuế nhà thầu nước ngoài (GTGT + TNDN) trước khi thanh toán.",
        "Rà soát quy chế thanh toán quốc tế, hợp đồng mua bản quyền phần mềm SaaS, quảng cáo nước ngoài và nghĩa vụ khấu trừ, nộp thay thuế nhà thầu nước ngoài.",
        "Cần kiểm tra điều khoản Net/Gross trong hợp đồng với nhà cung cấp nước ngoài để tránh phát sinh truy thu.",
    ),
    make_topic(
        "VN-TAX-014", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Quy định chứng từ điện tử, định mức công tác phí và phúc lợi được trừ",
        "THUE-TNDN-2020", "thue_tndn_2020",
        "Chi phúc lợi và công tác phí không có quy chế tài chính cụ thể", "Quy định chi phí được trừ thuế TNDN & Luật Kế toán 88/2015",
        "Các khoản chi công tác phí, phụ cấp điện thoại, trang phục và chi phúc lợi trực tiếp cho nhân viên dễ bị loại khỏi chi phí được trừ nếu không quy định rõ trong quy chế tài chính hoặc vượt trần 1 tháng lương bình quân.",
        "Chi phí phúc lợi trực tiếp cho người lao động được tính vào chi phí được trừ khi có đầy đủ hóa đơn, chứng từ và tổng số chi không quá 01 tháng lương bình quân thực tế thực hiện trong năm tính thuế; chi trang phục bằng tiền không quá 5 triệu đồng/người/năm.",
        "Rà soát quy chế công tác phí, định mức chi trang phục (5 triệu/năm), chi phúc lợi nhân viên (trần 1 tháng lương bình quân) và bộ chứng từ thanh toán hợp lệ.",
        "Đảm bảo mọi khoản phụ cấp và phúc lợi đều được quy định minh bạch trong Quy chế tài chính hoặc Thỏa ước lao động.",
    ),
    make_topic(
        "VN-TAX-015", "tax_accounting", "Thuế, Kế toán & Hóa đơn",
        "Định dạng chứng từ kế toán điện tử và kiểm soát chữ ký số kế toán",
        "KE-TOAN-2015", "ke_toan_2015",
        "Điều 18 Luật Kế toán 03/2003/QH11", "Điều 17, 19 Luật Kế toán 88/2015/QH13",
        "Quy trình kế toán cũ yêu cầu in toàn bộ phiếu thu, phiếu chi, sổ cái ra giấy ký tay mới coi là hợp lệ.",
        "Điều 17 và Điều 19 Luật Kế toán 2015 công nhận chứng từ điện tử có chữ ký điện tử phù hợp của người lập, kế toán trưởng và người duyệt là chứng từ kế toán hợp pháp, không bắt buộc in ra giấy trừ khi cơ quan có thẩm quyền yêu cầu kiểm tra bản giấy có dấu xác nhận.",
        "Rà soát quy trình lập chứng từ kế toán điện tử, ký số phiếu chi/sổ kế toán, phân quyền phê duyệt trên ERP và cơ chế đối chiếu bản in khi thanh tra thuế.",
        "Kiểm tra đồng bộ giữa quy chế kế toán và quy chế chữ ký số theo Luật Giao dịch điện tử 2023.",
    ),

    # ================= 2. CORPORATE GOVERNANCE (+10 -> 15) =================
    make_topic(
        "VN-CORP-006", "corporate", "Doanh nghiệp & Quản trị",
        "Quyền cổ đông phổ thông và nhóm cổ đông sở hữu từ 5%",
        "LDN-2014-2020", "ldn_2020",
        "Điều 114 Luật Doanh nghiệp 68/2014/QH13 (ngưỡng 10% nắm giữ liên tục 6 tháng)", "Điều 115 Luật Doanh nghiệp 59/2020/QH14",
        "Luật Doanh nghiệp 2014 yêu cầu cổ đông hoặc nhóm cổ đông phải sở hữu từ 10% cổ phần phổ thông liên tục ít nhất 06 tháng mới có quyền xem biên bản, kiến nghị chương trình họp và yêu cầu triệu tập ĐHĐCĐ bất thường.",
        "Điều 115 Luật Doanh nghiệp 2020 hạ ngưỡng xuống còn từ 05% tổng số cổ phần phổ thông (hoặc tỷ lệ nhỏ hơn theo Điều lệ) và bãi bỏ điều kiện phải nắm giữ liên tục 06 tháng, tăng mạnh quyền giám sát của cổ đông thiểu số.",
        "Rà soát Điều lệ công ty cổ phần về quyền của cổ đông hoặc nhóm cổ đông sở hữu từ 5% cổ phần (bỏ yêu cầu nắm giữ 6 tháng) trong việc tiếp cận hồ sơ và triệu tập ĐHĐCĐ.",
        "Cập nhật các Điều lệ ban hành trước 2021 vẫn còn ghi ngưỡng 10% và thời hạn 6 tháng.",
    ),
    make_topic(
        "VN-CORP-007", "corporate", "Doanh nghiệp & Quản trị",
        "Cơ cấu Hội đồng quản trị, thành viên độc lập và Ủy ban kiểm toán",
        "LDN-2014-2020", "ldn_2020",
        "Điều 134, 151 Luật Doanh nghiệp 68/2014/QH13", "Điều 137, 155, 161 Luật Doanh nghiệp 59/2020/QH14",
        "Mô hình quản trị không có Ban kiểm soát trước đây chưa quy định chi tiết cơ cấu, quyền và nghĩa vụ của Ủy ban kiểm toán trực thuộc HĐQT.",
        "Điều 137 và Điều 161 Luật Doanh nghiệp 2020 quy định rõ mô hình công ty cổ phần có Ủy ban kiểm toán trực thuộc HĐQT phải có ít nhất 20% số thành viên HĐQT là thành viên độc lập và Chủ tịch Ủy ban kiểm toán phải là thành viên độc lập HĐQT.",
        "Rà soát Điều lệ và quy chế hoạt động HĐQT về mô hình Ban kiểm soát hoặc Ủy ban kiểm toán, tiêu chuẩn thành viên độc lập HĐQT (tối thiểu 20%) và nhiệm kỳ quản trị.",
        "Đối chiếu số lượng thành viên HĐQT (3 đến 11 thành viên) và tiêu chuẩn thành viên độc lập tại Điều 155.",
    ),
    make_topic(
        "VN-CORP-008", "corporate", "Doanh nghiệp & Quản trị",
        "Trách nhiệm người quản lý doanh nghiệp và quyền khởi kiện của cổ đông",
        "LDN-2014-2020", "ldn_2020",
        "Điều 160, 161 Luật Doanh nghiệp 68/2014/QH13", "Điều 165, 166 Luật Doanh nghiệp 59/2020/QH14",
        "Quy chế quản trị cũ thường thiếu cơ chế quy trách nhiệm bồi thường cá nhân và thủ tục khởi kiện người quản lý vi phạm nghĩa vụ trung thực, cẩn trọng.",
        "Điều 165 và Điều 166 Luật Doanh nghiệp 2020 quy định nghĩa vụ trung thực, cẩn trọng của thành viên HĐQT, Giám đốc/Tổng Giám đốc và trao quyền cho cổ đông/nhóm cổ đông sở hữu từ 01% cổ phần phổ thông khởi kiện trách nhiệm cá nhân hoặc nhân danh công ty.",
        "Rà soát quy chế quản trị nội bộ về trách nhiệm trung thực, cẩn trọng của HĐQT/Ban Giám đốc, công khai lợi ích liên quan và cơ chế xử lý vi phạm nghĩa vụ người quản lý.",
        "Kiểm tra điều khoản bồi thường thiệt hại và bảo hiểm trách nhiệm người quản lý (D&O) nếu có.",
    ),
    make_topic(
        "VN-CORP-009", "corporate", "Doanh nghiệp & Quản trị",
        "Điều kiện chia cổ tức, phân phối lợi nhuận và mua lại cổ phần",
        "LDN-2014-2020", "ldn_2020",
        "Điều 132 Luật Doanh nghiệp 68/2014/QH13", "Điều 135, 136 Luật Doanh nghiệp 59/2020/QH14",
        "Nhiều quy chế tài chính chưa quy định chặt chẽ điều kiện thanh toán đủ nghĩa vụ nợ đến hạn sau khi trả cổ tức và mốc thời hạn 06 tháng thanh toán cổ tức.",
        "Điều 135 Luật Doanh nghiệp 2020 yêu cầu cổ tức phải được thanh toán đầy đủ trong thời hạn 06 tháng kể từ ngày kết thúc họp ĐHĐCĐ thường niên và chỉ được chi trả khi công ty đã hoàn thành nghĩa vụ thuế, trích lập quỹ và bảo đảm thanh toán đủ các khoản nợ đến hạn.",
        "Rà soát Điều lệ và quy chế phân phối lợi nhuận về điều kiện chi trả cổ tức, thời hạn thanh toán 06 tháng, chốt danh sách cổ đông và thu hồi cổ tức trả trái quy định.",
        "Đối chiếu nghĩa vụ khấu trừ 5% thuế TNCN khi chi trả cổ tức bằng tiền mặt cho cổ đông cá nhân.",
    ),
    make_topic(
        "VN-CORP-010", "corporate", "Doanh nghiệp & Quản trị",
        "Thông báo thay đổi nội dung đăng ký doanh nghiệp trong 10 ngày",
        "LDN-2014-2020", "ldn_2020",
        "Điều 31, 32 Luật Doanh nghiệp 68/2014/QH13", "Điều 30, 31 Luật Doanh nghiệp 59/2020/QH14",
        "Doanh nghiệp thường chậm cập nhật khi thay đổi ngành nghề kinh doanh, người đại diện, địa chỉ trụ sở hoặc cổ đông là nhà đầu tư nước ngoài.",
        "Điều 30 và Điều 31 Luật Doanh nghiệp 2020 bắt buộc đăng ký hoặc thông báo thay đổi nội dung đăng ký doanh nghiệp với Cơ quan đăng ký kinh doanh trong thời hạn 10 ngày kể từ ngày có thay đổi.",
        "Rà soát quy trình pháp chế doanh nghiệp về thời hạn 10 ngày thông báo thay đổi ngành nghề, vốn điều lệ, người đại diện theo pháp luật, trụ sở và thông tin thuế.",
        "Gắn nhắc hạn 10 ngày làm việc sau mỗi nghị quyết ĐHĐCĐ/HĐTV làm thay đổi đăng ký doanh nghiệp.",
    ),
    make_topic(
        "VN-CORP-011", "corporate", "Doanh nghiệp & Quản trị",
        "Tạm ngừng kinh doanh, chấm dứt chi nhánh và giải thể doanh nghiệp",
        "LDN-2014-2020", "ldn_2020",
        "Điều 200 Luật Doanh nghiệp 68/2014/QH13 (thông báo trước 15 ngày)", "Điều 206, 207, 208 Luật Doanh nghiệp 59/2020/QH14",
        "Luật Doanh nghiệp 2014 yêu cầu thông báo tạm ngừng kinh doanh chậm nhất 15 ngày trước khi tạm ngừng.",
        "Điều 206 Luật Doanh nghiệp 2020 rút ngắn thời hạn thông báo tạm ngừng kinh doanh xuống chậm nhất 03 ngày làm việc trước ngày tạm ngừng; quy định chặt thứ tự thanh toán nợ lương, BHXH, thuế và nợ khác khi giải thể.",
        "Rà soát quy trình pháp lý khi tạm ngừng hoạt động (thông báo trước 03 ngày làm việc), đóng cửa chi nhánh/văn phòng đại diện và thứ tự thanh toán nghĩa vụ khi giải thể.",
        "Lưu ý nghĩa vụ quyết toán thuế và chốt sổ BHXH cho người lao động trước khi chấm dứt đơn vị phụ thuộc.",
    ),
    make_topic(
        "VN-CORP-012", "corporate", "Doanh nghiệp & Quản trị",
        "Chào bán cổ phần riêng lẻ, chào bán cho cổ đông hiện hữu & tăng vốn",
        "LDN-2014-2020", "ldn_2020",
        "Điều 123, 124 Luật Doanh nghiệp 68/2014/QH13", "Điều 123, 124, 125 Luật Doanh nghiệp 59/2020/QH14",
        "Quy trình tăng vốn điều lệ trong nhiều Điều lệ cũ chưa cập nhật rõ thủ tục đăng ký thay đổi vốn trong 10 ngày và quyền ưu tiên mua của cổ đông hiện hữu.",
        "Điều 123–125 Luật Doanh nghiệp 2020 quy định chi tiết trình tự chào bán cổ phần cho cổ đông hiện hữu (thời hạn thông báo tối thiểu 15 ngày trước ngày kết thúc đăng ký mua), chào bán riêng lẻ và đăng ký thay đổi vốn điều lệ trong 10 ngày kể từ ngày hoàn thành đợt bán.",
        "Rà soát Điều lệ công ty về thủ tục tăng vốn điều lệ, quyền ưu tiên mua cổ phần của cổ đông hiện hữu, chào bán riêng lẻ và thời hạn đăng ký thay đổi vốn.",
        "Kiểm tra bổ sung Luật Chứng khoán 2019 nếu là công ty đại chúng thực hiện chào bán cổ phần.",
    ),
    make_topic(
        "VN-CORP-013", "corporate", "Doanh nghiệp & Quản trị",
        "Chuyển đổi loại hình, chia, tách, hợp nhất và sáp nhập doanh nghiệp",
        "LDN-2014-2020", "ldn_2020",
        "Điều 192–199 Luật Doanh nghiệp 68/2014/QH13", "Điều 198–205 Luật Doanh nghiệp 59/2020/QH14",
        "Quy chế tổ chức lại doanh nghiệp cũ thường thiếu quy định thông báo cho người lao động, chủ nợ trong 15 ngày và kiểm soát tập trung kinh tế.",
        "Điều 198–205 Luật Doanh nghiệp 2020 quy định rõ hợp đồng sáp nhập/hợp nhất phải gửi đến tất cả chủ nợ và thông báo cho người lao động biết trong thời hạn 15 ngày kể từ ngày thông qua, đồng thời tuân thủ quy định kiểm soát tập trung kinh tế theo Luật Cạnh tranh.",
        "Rà soát quy trình M&A, sáp nhập, hợp nhất, chia tách hoặc chuyển đổi loại hình doanh nghiệp, nghĩa vụ thông báo chủ nợ và người lao động trong 15 ngày.",
        "Đối chiếu đồng bộ với Điều 43 Bộ luật Lao động về phương án sử dụng lao động khi sáp nhập/chia tách.",
    ),
    make_topic(
        "VN-CORP-014", "corporate", "Doanh nghiệp & Quản trị",
        "Thẩm quyền Hội đồng thành viên và Chủ tịch công ty TNHH",
        "LDN-2014-2020", "ldn_2020",
        "Điều 56, 59, 60 Luật Doanh nghiệp 68/2014/QH13", "Điều 55, 58, 59 Luật Doanh nghiệp 59/2020/QH14",
        "Điều lệ công ty TNHH cũ nhiều nơi vẫn ghi tỷ lệ dự họp lần 1 là 65% nhưng chưa làm rõ ngưỡng quyết định dự án đầu tư/bán tài sản từ 50% tổng giá trị tài sản.",
        "Điều 55–59 Luật Doanh nghiệp 2020 xác định rõ thẩm quyền HĐTV quyết định dự án đầu tư, bán tài sản có giá trị từ 50% tổng giá trị tài sản trở lên (hoặc tỷ lệ nhỏ hơn trong Điều lệ), điều kiện họp lần 1 từ 65% vốn điều lệ và tỷ lệ thông qua nghị quyết 65% / 75%.",
        "Rà soát Điều lệ công ty TNHH về phân cấp thẩm quyền giữa HĐTV, Chủ tịch HĐTV và Giám đốc, ngưỡng phê duyệt đầu tư/bán tài sản 50% và tỷ lệ biểu quyết 65%/75%.",
        "Kiểm tra đối với công ty TNHH 1 thành viên do tổ chức làm chủ sở hữu theo Điều 79–85 Luật Doanh nghiệp.",
    ),
    make_topic(
        "VN-CORP-015", "corporate", "Doanh nghiệp & Quản trị",
        "Tổ chức ĐHĐCĐ thường niên trong 04 tháng và triệu tập họp hợp lệ",
        "LDN-2014-2020", "ldn_2020",
        "Điều 136, 139 Luật Doanh nghiệp 68/2014/QH13 (gửi thông báo mời họp trước 10 ngày)", "Điều 139, 143 Luật Doanh nghiệp 59/2020/QH14",
        "Luật Doanh nghiệp 2014 quy định gửi thông báo mời họp ĐHĐCĐ chậm nhất 10 ngày trước ngày khai mạc.",
        "Điều 139 và Điều 143 Luật Doanh nghiệp 2020 giữ mốc họp ĐHĐCĐ thường niên trong 04 tháng kể từ ngày kết thúc năm tài chính (gia hạn tối đa 06 tháng) và tăng thời hạn gửi thông báo mời họp lên chậm nhất 21 ngày trước ngày khai mạc.",
        "Rà soát Điều lệ và quy trình tổ chức Đại hội đồng cổ đông thường niên (mốc 04 tháng), thời hạn gửi thông báo mời họp tối thiểu 21 ngày và công bố tài liệu họp.",
        "Cập nhật ngay các Điều lệ cũ còn ghi thời hạn gửi thông báo mời họp ĐHĐCĐ 10 ngày hoặc 15 ngày.",
    ),

    # ================= 3. DATA & CYBERSECURITY (+10 -> 14) =================
    make_topic(
        "VN-DATA-005", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Nguyên tắc sự đồng ý (Consent) và thu hồi đồng ý xử lý dữ liệu cá nhân",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Điều 11 Nghị định 13/2023/NĐ-CP", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về sự đồng ý của chủ thể dữ liệu",
        "Nhiều biểu mẫu đăng ký hoặc chính sách cũ sử dụng cơ chế mặc định đồng ý (im lặng là đồng ý) hoặc gộp chung điều khoản đồng ý xử lý dữ liệu vào điều khoản sử dụng.",
        "Luật 91/2025/QH15 khẳng định sự im lặng hoặc không phản hồi không được coi là sự đồng ý; sự đồng ý phải rõ ràng, cụ thể cho từng mục đích, có thể kiểm chứng được và chủ thể dữ liệu có quyền rút lại sự đồng ý bất cứ lúc nào.",
        "Rà soát chính sách quyền riêng tư, biểu mẫu thu thập dữ liệu khách hàng/nhân sự, cơ chế xác nhận đồng ý rõ ràng (opt-in) và quy trình cho phép rút lại sự đồng ý.",
        "Loại bỏ các ô đánh dấu chọn sẵn (pre-ticked checkbox) trên website, ứng dụng và mẫu đơn nội bộ.",
    ),
    make_topic(
        "VN-DATA-006", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Bảo vệ dữ liệu cá nhân nhạy cảm (sinh trắc học, y tế, tài chính, vị trí)",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Điều 2, 28 Nghị định 13/2023/NĐ-CP", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về dữ liệu cá nhân nhạy cảm",
        "Doanh nghiệp thường thu thập dấu vân tay, khuôn mặt chấm công, hồ sơ khám sức khỏe hoặc thông tin tài khoản ngân hàng nhưng áp dụng chung mức bảo mật với dữ liệu thông thường.",
        "Luật 91/2025/QH15 yêu cầu áp dụng biện pháp bảo vệ tăng cường đối với dữ liệu cá nhân nhạy cảm (sinh trắc học, sức khỏe, tài chính, vị trí địa lý): chỉ định bộ phận/nhân sự bảo vệ dữ liệu, mã hóa, phân quyền truy cập tối thiểu và thông báo rõ cho chủ thể dữ liệu.",
        "Rà soát quy chế chấm công sinh trắc học (vân tay, khuôn mặt), lưu trữ hồ sơ sức khỏe nhân viên, thông tin tài chính khách hàng và biện pháp mã hóa dữ liệu nhạy cảm.",
        "Kiểm tra riêng hệ thống máy chấm công khuôn mặt/vân tay và hồ sơ khám sức khỏe định kỳ.",
    ),
    make_topic(
        "VN-DATA-007", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Đáp ứng quyền của chủ thể dữ liệu (xem, chỉnh sửa, xóa trong 72 giờ)",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Điều 9, 14, 16 Nghị định 13/2023/NĐ-CP", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về quyền chủ thể dữ liệu",
        "Quy trình chăm sóc khách hàng và nhân sự cũ chưa quy định thời hạn cụ thể để cung cấp, chỉnh sửa, hạn chế xử lý hoặc xóa dữ liệu theo yêu cầu cá nhân.",
        "Doanh nghiệp phải thiết lập kênh tiếp nhận và thực hiện yêu cầu cung cấp, chỉnh sửa, hạn chế xử lý hoặc xóa dữ liệu cá nhân trong thời hạn luật định (72 giờ đối với yêu cầu hạn chế/cung cấp theo quy chuẩn), trừ trường hợp pháp luật yêu cầu lưu trữ bắt buộc.",
        "Rà soát quy trình tiếp nhận và giải quyết yêu cầu tra cứu, chỉnh sửa, xóa hoặc hạn chế xử lý dữ liệu cá nhân của khách hàng và nhân viên trong mốc 72 giờ.",
        "Phân định rõ dữ liệu được xóa ngay với chứng từ kế toán/BHXH phải lưu theo luật chuyên ngành.",
    ),
    make_topic(
        "VN-DATA-008", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Bảo vệ dữ liệu cá nhân của trẻ em và nhóm đối tượng yếu thế",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Điều 20 Nghị định 13/2023/NĐ-CP", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về dữ liệu trẻ em",
        "Các chương trình giáo dục, thương mại điện tử hoặc phúc lợi cho con em nhân viên thường thu thập thông tin trẻ em mà chưa có xác minh tuổi và sự đồng ý hợp lệ.",
        "Việc xử lý dữ liệu cá nhân của trẻ em phải bảo vệ quyền và lợi ích tốt nhất của trẻ; với trẻ từ đủ 7 tuổi trở lên cần có cả sự đồng ý của trẻ và sự đồng ý của cha, mẹ hoặc người giám hộ theo quy định.",
        "Rà soát chính sách thu thập thông tin con em nhân viên (giảm trừ gia cảnh, quà thiếu nhi) hoặc người dùng dưới 16 tuổi, xác minh độ tuổi và xin đồng ý của cha mẹ/người giám hộ.",
        "Kiểm tra biểu mẫu đăng ký người phụ thuộc và hoạt động marketing có hình ảnh trẻ em.",
    ),
    make_topic(
        "VN-DATA-009", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Hợp đồng xử lý dữ liệu (DPA) với nhà cung cấp dịch vụ & bên thứ ba",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Điều 39 Nghị định 13/2023/NĐ-CP", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về Bên kiểm soát & Bên xử lý dữ liệu",
        "Doanh nghiệp thuê ngoài dịch vụ tính lương, gửi email marketing, CRM hoặc tổng đài CSKH nhưng chỉ ký hợp đồng dịch vụ chung mà thiếu phụ lục bảo vệ dữ liệu.",
        "Khi giao cho Bên xử lý dữ liệu thực hiện xử lý dữ liệu cá nhân, Bên kiểm soát phải ký hợp đồng hoặc thỏa thuận xử lý dữ liệu (DPA) quy định rõ mục đích, phạm vi, biện pháp kỹ thuật, nghĩa vụ bảo mật và trách nhiệm xóa/trả dữ liệu khi chấm dứt hợp đồng.",
        "Rà soát hợp đồng thuê ngoài CNTT, phần mềm nhân sự/CRM, đối tác giao nhận và bổ sung phụ lục thỏa thuận xử lý dữ liệu cá nhân (DPA).",
        "Lập danh sách toàn bộ nhà cung cấp phần mềm (SaaS/outsourcing) đang tiếp cận dữ liệu công ty.",
    ),
    make_topic(
        "VN-DATA-010", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Giá trị pháp lý của hợp đồng điện tử và điều kiện giao kết trực tuyến",
        "GDDT-2023", "gddt_2023",
        "Điều 33–38 Luật Giao dịch điện tử 51/2005/QH11", "Điều 34, 35, 36 Luật Giao dịch điện tử 20/2023/QH15",
        "Luật 2005 chưa quy định rõ nguyên tắc giao kết, thực hiện hợp đồng điện tử qua hệ thống thông tin tự động và vai trò của tổ chức chứng thực hợp đồng điện tử.",
        "Từ 01/07/2024, Điều 34–36 Luật Giao dịch điện tử 20/2023/QH15 quy định rõ giá trị pháp lý không thể bị phủ nhận của hợp đồng điện tử, nguyên tắc giao kết qua hệ thống thông tin phục vụ giao dịch điện tử và cơ chế xác nhận thời điểm gửi/nhận thông điệp dữ liệu.",
        "Rà soát quy chế ký kết hợp đồng điện tử với khách hàng, nhà cung cấp, cơ chế lưu vết thời điểm gửi–nhận và tính toàn vẹn của thông điệp dữ liệu.",
        "Đảm bảo hệ thống ký hợp đồng điện tử lưu đủ log xác thực danh tính và dấu thời gian.",
    ),
    make_topic(
        "VN-DATA-011", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Chuyển đổi giữa văn bản giấy và thông điệp dữ liệu số hóa",
        "GDDT-2023", "gddt_2023",
        "Luật Giao dịch điện tử 51/2005/QH11 (chưa quy định đủ điều kiện chuyển đổi 2 chiều)", "Điều 12 Luật Giao dịch điện tử 20/2023/QH15",
        "Nhiều quy trình văn thư số hóa chỉ scan bản giấy sang PDF lưu trữ mà không gắn chữ ký số xác nhận chuyển đổi hoặc ký hiệu nhận diện bản chuyển đổi.",
        "Điều 12 Luật Giao dịch điện tử 20/2023/QH15 quy định 03 điều kiện bắt buộc để thông điệp dữ liệu chuyển đổi từ bản giấy (và ngược lại) có giá trị pháp lý như bản gốc: bảo đảm toàn vẹn nội dung, có ký hiệu riêng xác nhận đã chuyển đổi và có chữ ký số/xác nhận của cơ quan, tổ chức thực hiện.",
        "Rà soát quy chế văn thư, số hóa hồ sơ giấy sang bản điện tử, đóng dấu/ký số xác nhận chuyển đổi và điều kiện lưu giữ hoặc hủy bản giấy.",
        "Phân biệt tài liệu chỉ scan tham khảo với bản điện tử chuyển đổi có giá trị pháp lý tương đương bản gốc.",
    ),
    make_topic(
        "VN-DATA-012", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Quản lý chứng thư chữ ký số và dấu thời gian (Timestamp)",
        "GDDT-2023", "gddt_2023",
        "Nghị định 130/2018/NĐ-CP", "Điều 22, 23, 28 Luật Giao dịch điện tử 20/2023/QH15",
        "Quy chế quản lý USB Token chữ ký số nội bộ thường thiếu quy định thu hồi ngay khi nhân sự nghỉ việc hoặc kiểm tra hiệu lực chứng thư tại thời điểm ký.",
        "Luật Giao dịch điện tử 20/2023/QH15 quy định chữ ký số hợp lệ phải gắn với chứng thư chữ ký số còn hiệu lực tại thời điểm ký (xác thực qua dịch vụ cấp dấu thời gian), được tạo lập an toàn và có quy trình kiểm soát, thu hồi khi lộ khóa bí mật hoặc thay đổi người đại diện.",
        "Rà soát quy chế quản lý USB Token, HSM, chữ ký số doanh nghiệp và cá nhân, sử dụng dấu thời gian (timestamp) và thu hồi chứng thư khi nhân sự bàn giao.",
        "Cấm dùng chung USB Token giữa nhiều nhân viên mà không có nhật ký phân quyền ký duyệt.",
    ),
    make_topic(
        "VN-DATA-013", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Phân loại cấp độ an toàn hệ thống thông tin và kiểm tra lỗ hổng",
        "ANM-2022", "anm_2022",
        "Nghị định 85/2016/NĐ-CP", "Luật An ninh mạng 24/2018/QH14 & Nghị định 53/2022/NĐ-CP",
        "Nhiều doanh nghiệp vận hành hệ thống ERP, website bán hàng, dữ liệu khách hàng nhưng chưa xây dựng hồ sơ đề xuất cấp độ an toàn hệ thống thông tin và kiểm thử xâm nhập định kỳ.",
        "Doanh nghiệp vận hành hệ thống thông tin quan trọng hoặc cung cấp dịch vụ trực tuyến phải triển khai phương án bảo vệ hệ thống theo cấp độ, sao lưu dự phòng định kỳ, rà quét lỗ hổng bảo mật và kiểm soát truy cập đặc quyền.",
        "Rà soát chính sách an toàn thông tin CNTT, phân cấp bảo vệ hệ thống, sao lưu dự phòng (backup/DR), quản lý tài khoản quản trị (PAM) và đánh giá lỗ hổng bảo mật định kỳ.",
        "Kết hợp chính sách mật khẩu, xác thực đa yếu tố (MFA) và nhật ký truy cập tập trung.",
    ),
    make_topic(
        "VN-DATA-014", "data_cyber", "Dữ liệu & An toàn thông tin",
        "Kiểm soát tiếp thị trực tiếp, tin nhắn rác & cuộc gọi quảng cáo",
        "DU-LIEU-CA-NHAN-2026", "du_lieu_ca_nhan_2025",
        "Nghị định 91/2020/NĐ-CP & Điều 21 Nghị định 13/2023", "Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 về tiếp thị & quảng cáo",
        "Hoạt động gọi điện telesales, gửi SMS/email quảng cáo hàng loạt thường sử dụng dữ liệu thu thập từ bên thứ ba mà không có cơ chế từ chối nhận tin (opt-out).",
        "Doanh nghiệp kinh doanh dịch vụ tiếp thị, giới thiệu sản phẩm chỉ được sử dụng dữ liệu cá nhân của khách hàng khi có sự đồng ý rõ ràng về nội dung, phương thức, tần suất gửi tin và phải cung cấp phương thức từ chối nhận quảng cáo đơn giản, miễn phí.",
        "Rà soát quy chế Marketing, telesales, gửi email/SMS quảng cáo, danh sách từ chối nhận tin (DNC/opt-out) và nguồn gốc hợp pháp của dữ liệu khách hàng.",
        "Nghiêm cấm mua bán trái phép danh sách số điện thoại, email cá nhân cho mục đích quảng cáo.",
    ),

    # ================= 4. PROCUREMENT & INVESTMENT (+9 -> 14) =================
    make_topic(
        "VN-PROC-006", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Hạn mức chỉ định thầu, chào hàng cạnh tranh & mua sắm trực tiếp",
        "DAU-THAU-2023", "dau_thau_2023",
        "Điều 22 Luật Đấu thầu 43/2013/QH13", "Điều 23, 24, 25 Luật Đấu thầu 22/2023/QH15 & NĐ 24/2024",
        "Quy chế mua sắm cũ áp dụng hạn mức chỉ định thầu và điều kiện mua sắm trực tiếp theo Luật Đấu thầu 2013 đã hết hiệu lực.",
        "Từ 01/01/2024, Luật Đấu thầu 22/2023/QH15 và Nghị định 24/2024/NĐ-CP điều chỉnh cụ thể các trường hợp và hạn mức chỉ định thầu rút gọn, chào hàng cạnh tranh (không quá 05 tỷ đồng), chào giá trực tuyến và mua sắm trực tiếp.",
        "Rà soát quy chế mua sắm nội bộ về hạn mức chỉ định thầu, chào hàng cạnh tranh (mốc 5 tỷ đồng), chào giá trực tuyến và thẩm quyền phê duyệt hình thức lựa chọn nhà thầu.",
        "Kiểm tra riêng nếu doanh nghiệp là doanh nghiệp nhà nước hoặc sử dụng vốn ngân sách nhà nước.",
    ),
    make_topic(
        "VN-PROC-007", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Tiêu chuẩn đánh giá hồ sơ dự thầu (E-HSDT) và cấm cài cắm tiêu chí",
        "DAU-THAU-2023", "dau_thau_2023",
        "Điều 44 Luật Đấu thầu 43/2013/QH13", "Điều 44, 58 Luật Đấu thầu 22/2023/QH15 & NĐ 24/2024",
        "Một số hồ sơ mời thầu cũ nêu nhãn hiệu, xuất xứ cụ thể hoặc yêu cầu giấy phép bán hàng của nhà sản xuất làm hạn chế cạnh tranh.",
        "Luật Đấu thầu 22/2023/QH15 nghiêm cấm nêu các điều kiện nhằm hạn chế sự tham gia của nhà thầu hoặc tạo lợi thế cho một/một số nhà thầu (như nêu nhãn hiệu, xuất xứ cụ thể không thuộc ngoại lệ kỹ thuật); chuẩn hóa phương pháp giá thấp nhất, giá đánh giá và kết hợp kỹ thuật–giá.",
        "Rà soát quy trình lập hồ sơ mời thầu (HSMT), tiêu chuẩn kỹ thuật, cấm nêu nhãn hiệu/xuất xứ hạn chế cạnh tranh và phương pháp chấm điểm đánh giá nhà thầu.",
        "Kiểm tra mẫu yêu cầu kỹ thuật của các phòng ban chuyên môn trước khi phát hành HSMT.",
    ),
    make_topic(
        "VN-PROC-008", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Giải quyết kiến nghị trong đấu thầu và xử lý vi phạm cấm tham gia",
        "DAU-THAU-2023", "dau_thau_2023",
        "Điều 91, 92 Luật Đấu thầu 43/2013/QH13", "Điều 89, 90, 91 Luật Đấu thầu 22/2023/QH15",
        "Quy chế mua sắm thường không quy định thời hạn 10 ngày tiếp nhận, trả lời kiến nghị nhà thầu và cơ chế lưu trữ hồ sơ đấu thầu.",
        "Điều 89–91 Luật Đấu thầu 22/2023/QH15 quy định quy trình, thời hạn tiếp nhận và giải quyết kiến nghị về HSMT và kết quả lựa chọn nhà thầu (10 ngày kể từ ngày đăng tải kết quả), kèm chế tài cấm tham gia hoạt động đấu thầu từ 06 tháng đến 05 năm với hành vi gian lận, thông thầu.",
        "Rà soát quy trình tiếp nhận kiến nghị của nhà thầu, thời hạn trả lời kiến nghị, lưu trữ hồ sơ lựa chọn nhà thầu và danh sách kiểm tra nhà thầu bị cấm tham gia.",
        "Gắn quy trình kiểm tra uy tín và lịch sử vi phạm nhà thầu trên Hệ thống mạng đấu thầu quốc gia.",
    ),
    make_topic(
        "VN-PROC-009", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Lập kế hoạch lựa chọn nhà thầu, quản lý nhà thầu phụ & chuyển nhượng thầu",
        "DAU-THAU-2023", "dau_thau_2023",
        "Điều 35, 89 Luật Đấu thầu 43/2013/QH13", "Điều 16, 37, 67 Luật Đấu thầu 22/2023/QH15",
        "Nhiều hợp đồng mua sắm/xây lắp chưa kiểm soát tỷ lệ giao việc cho nhà thầu phụ, dẫn tới rủi ro chuyển nhượng thầu trái phép.",
        "Luật Đấu thầu 22/2023/QH15 nghiêm cấm hành vi chuyển nhượng thầu vượt tỷ lệ cho phép (từ 10% trở lên hoặc dưới 10% nhưng trên 50 tỷ đồng sau khi trừ phần nhà thầu phụ kê khai); mọi việc sử dụng nhà thầu phụ ngoài danh sách phải được chủ đầu tư chấp thuận.",
        "Rà soát mẫu hợp đồng nhà thầu, điều khoản quản lý nhà thầu phụ, cấm chuyển nhượng thầu trái phép và quy trình phê duyệt kế hoạch lựa chọn nhà thầu.",
        "Kiểm tra điều khoản kiểm soát nhà thầu phụ trong hợp đồng thi công và cung cấp dịch vụ CNTT.",
    ),
    make_topic(
        "VN-PROC-010", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Thủ tục điều chỉnh dự án đầu tư, ký quỹ bảo đảm thực hiện dự án",
        "DAU-TU-2020", "dau_tu_2020",
        "Điều 40, 42 Luật Đầu tư 67/2014/QH13", "Điều 41, 43 Luật Đầu tư 61/2020/QH14",
        "Quy trình quản lý dự án cũ chưa cập nhật rõ các trường hợp bắt buộc điều chỉnh chủ trương đầu tư (tăng tổng vốn >= 20%, kéo dài tiến độ quá 24 tháng) và mức ký quỹ 1%–3%.",
        "Điều 41 và Điều 43 Luật Đầu tư 2020 quy định rõ trường hợp phải điều chỉnh chấp thuận chủ trương đầu tư (như thay đổi tổng vốn từ 20% trở lên, kéo dài tiến độ quá 24 tháng) và nghĩa vụ ký quỹ hoặc bảo lãnh ngân hàng từ 1% đến 3% vốn đầu tư của dự án được Nhà nước giao đất/cho thuê đất.",
        "Rà soát quy chế quản lý dự án đầu tư, thủ tục điều chỉnh Giấy chứng nhận đăng ký đầu tư (IRC), mốc tiến độ 24 tháng và nghĩa vụ ký quỹ bảo đảm dự án 1%–3%.",
        "Theo dõi sát mốc tiến độ thực hiện dự án để kịp làm thủ tục gia hạn, tránh bị chấm dứt dự án.",
    ),
    make_topic(
        "VN-PROC-011", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Đầu tư theo hình thức góp vốn, mua cổ phần (M&A) có yếu tố nước ngoài",
        "DAU-TU-2020", "dau_tu_2020",
        "Điều 26 Luật Đầu tư 67/2014/QH13", "Điều 24, 25, 26 Luật Đầu tư 61/2020/QH14",
        "Doanh nghiệp nhận vốn đầu tư nước ngoài thường nhầm lẫn các trường hợp phải xin chấp thuận góp vốn, mua cổ phần (M&A approval) với Sở Kế hoạch và Đầu tư.",
        "Điều 26 Luật Đầu tư 2020 quy định nhà đầu tư nước ngoài phải thực hiện thủ tục đăng ký góp vốn, mua cổ phần/phần vốn góp khi làm tăng tỷ lệ sở hữu nước ngoài trong ngành tiếp cận thị trường có điều kiện, làm tăng tỷ lệ sở hữu từ dưới 50% lên trên 50%, hoặc doanh nghiệp có quyền sử dụng đất tại khu vực ảnh hưởng quốc phòng, an ninh.",
        "Rà soát quy trình huy động vốn ngoại, chuyển nhượng cổ phần cho nhà đầu tư nước ngoài (ngưỡng 50% vốn điều lệ), danh mục tiếp cận thị trường và tài khoản vốn đầu tư trực tiếp.",
        "Kiểm tra điều kiện mở tài khoản vốn đầu tư trực tiếp (DICA) khi nhà đầu tư nước ngoài nắm trên 50%.",
    ),
    make_topic(
        "VN-PROC-012", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Kiểm soát tập trung kinh tế & ngưỡng thông báo M&A theo Luật Cạnh tranh",
        "CANH-TRANH-2018", "canh_tranh_2018",
        "Điều 20 Luật Cạnh tranh 27/2004/QH11 (chỉ xét thị phần kết hợp 30%–50%)", "Điều 30, 33 Luật Cạnh tranh 23/2018/QH14 & NĐ 35/2020",
        "Luật Cạnh tranh 2004 chỉ yêu cầu thông báo tập trung kinh tế dựa trên tiêu chí thị phần kết hợp.",
        "Luật Cạnh tranh 2018 và Nghị định 35/2020 quy định 04 tiêu chí ngưỡng thông báo tập trung kinh tế (tổng tài sản >= 3.000 tỷ, tổng doanh thu >= 3.000 tỷ, giá trị giao dịch >= 1.000 tỷ đồng, hoặc thị phần kết hợp >= 20%) phải nộp hồ sơ thông báo tới Ủy ban Cạnh tranh Quốc gia trước khi thực hiện M&A.",
        "Rà soát quy trình thẩm định pháp lý M&A, mua bán sáp nhập doanh nghiệp, liên doanh và kiểm tra 04 ngưỡng thông báo tập trung kinh tế theo Luật Cạnh tranh 2018.",
        "Áp dụng cả với các giao dịch M&A thực hiện ngoài lãnh thổ Việt Nam nếu có tác động tới thị trường Việt Nam.",
    ),
    make_topic(
        "VN-PROC-013", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Cấm thỏa thuận hạn chế cạnh tranh (ấn định giá, chia thị trường)",
        "CANH-TRANH-2018", "canh_tranh_2018",
        "Điều 8, 9 Luật Cạnh tranh 27/2004/QH11", "Điều 11, 12 Luật Cạnh tranh 23/2018/QH14",
        "Một số chính sách phân phối, đại lý hoặc trao đổi hiệp hội còn chứa điều khoản ấn định giá bán lại hoặc phân chia vùng địa lý tiêu thụ có nguy cơ vi phạm luật cạnh tranh.",
        "Điều 11 và Điều 12 Luật Cạnh tranh 2018 cấm tuyệt đối các thỏa thuận ngang về ấn định giá hàng hóa, phân chia khách hàng/thị trường, hạn chế sản lượng và thông đồng trong đấu thầu; đồng thời kiểm soát thỏa thuận dọc gây tác động hạn chế cạnh tranh đáng kể.",
        "Rà soát chính sách đại lý, hợp đồng phân phối, thỏa thuận giá bán lại, phân chia khu vực kinh doanh và quy tắc trao đổi thông tin với đối thủ cạnh tranh.",
        "Đào tạo đội ngũ kinh doanh không trao đổi bảng giá tương lai hoặc chia vùng khách hàng với đối thủ.",
    ),
    make_topic(
        "VN-PROC-014", "procurement_investment", "Đấu thầu, Mua sắm & Đầu tư",
        "Kiểm soát lạm dụng vị trí thống lĩnh thị trường (từ 30% thị phần)",
        "CANH-TRANH-2018", "canh_tranh_2018",
        "Điều 11, 13 Luật Cạnh tranh 27/2004/QH11", "Điều 24, 27 Luật Cạnh tranh 23/2018/QH14",
        "Doanh nghiệp đầu ngành thường thiếu quy trình rà soát điều khoản độc quyền, bán kèm hoặc chiết khấu trung thành theo chuẩn kiểm soát vị trí thống lĩnh.",
        "Điều 24 và Điều 27 Luật Cạnh tranh 2018 xác định doanh nghiệp có vị trí thống lĩnh khi có sức mạnh thị trường đáng kể hoặc thị phần từ 30% trở lên, nghiêm cấm bán dưới giá thành toàn bộ nhằm loại bỏ đối thủ, áp đặt điều kiện thương mại bất lợi hoặc ép buộc ký độc quyền.",
        "Rà soát chính sách chiết khấu thương mại, điều khoản độc quyền nhà phân phối, bán kèm sản phẩm và định giá bán đối với nhóm ngành doanh nghiệp có thị phần lớn.",
        "Đánh giá rủi ro lạm dụng vị trí thống lĩnh trước khi tung chính sách chiết khấu độc quyền đại lý.",
    ),

    # ================= 5. COMMERCE & CONSUMER (+9 -> 13) =================
    make_topic(
        "VN-CM-005", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Bảo vệ quyền lợi người tiêu dùng dễ bị tổn thương",
        "BVNTD-2023", "bvntd_2023",
        "Luật Bảo vệ quyền lợi người tiêu dùng 59/2010/QH12 (chưa có điều khoản riêng)", "Điều 8 Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
        "Quy trình chăm sóc khách hàng cũ áp dụng đồng nhất cho mọi đối tượng, chưa có cơ chế ưu tiên bảo vệ người cao tuổi, người khuyết tật, trẻ em và phụ nữ mang thai.",
        "Từ 01/07/2024, Điều 8 Luật 19/2023/QH15 định danh 07 nhóm người tiêu dùng dễ bị tổn thương và yêu cầu doanh nghiệp xây dựng cơ chế ưu tiên tiếp nhận, giải quyết khiếu nại, chống kỳ thị và bảo đảm quyền được giải thích rõ ràng khi giao dịch.",
        "Rà soát quy trình chăm sóc khách hàng, chính sách tiếp nhận khiếu nại và bảo vệ 07 nhóm người tiêu dùng dễ bị tổn thương (người cao tuổi, trẻ em, người khuyết tật...).",
        "Cập nhật kịch bản tổng đài CSKH và quy trình ưu tiên xử lý yêu cầu cho nhóm khách hàng dễ bị tổn thương.",
    ),
    make_topic(
        "VN-CM-006", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Trách nhiệm của nền tảng số trung gian & minh bạch quảng cáo người có ảnh hưởng",
        "BVNTD-2023", "bvntd_2023",
        "Luật Bảo vệ quyền lợi NTD 59/2010/QH12 (chưa điều chỉnh KOL/KOC và nền tảng số)", "Điều 22, 39 Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
        "Hoạt động bán hàng qua livestream, KOL/KOC và ứng dụng số trước đây thiếu quy định bắt buộc thông báo trước nội dung được tài trợ và cơ chế minh bạch xếp hạng sản phẩm.",
        "Từ 01/07/2024, Điều 22 và Điều 39 Luật 19/2023/QH15 bắt buộc người có ảnh hưởng (KOL/KOC) phải thông báo trước cho người tiêu dùng về việc mình được tài trợ khi cung cấp thông tin sản phẩm; nền tảng số trung gian phải công khai tiêu chí xếp hạng tìm kiếm, gỡ bỏ nội dung vi phạm và bảo vệ dữ liệu giao dịch.",
        "Rà soát hợp đồng thuê KOL/KOC, kịch bản livestream bán hàng, gắn nhãn nội dung tài trợ và quy chế vận hành ứng dụng/sàn thương mại điện tử.",
        "Bổ sung điều khoản bắt buộc gắn nhãn tài trợ và chịu trách nhiệm thông tin đúng sự thật trong hợp đồng KOL/KOC.",
    ),
    make_topic(
        "VN-CM-007", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Cung cấp dịch vụ liên tục (thuê bao, gói định kỳ) & quyền đơn phương chấm dứt của NTD",
        "BVNTD-2023", "bvntd_2023",
        "Luật 59/2010/QH12 (chưa tách riêng nghĩa vụ dịch vụ cung cấp liên tục)", "Điều 41, 42, 43 Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
        "Nhiều gói dịch vụ thuê bao, phần mềm định kỳ hoặc thẻ hội viên tự động gia hạn không thông báo trước và không cho phép khách hàng hủy dễ dàng.",
        "Từ 01/07/2024, Điều 41–43 Luật 19/2023/QH15 quy định tổ chức cung cấp dịch vụ liên tục phải thông báo công khai đại diện tại Việt Nam, không được yêu cầu thanh toán trước khi cung cấp dịch vụ trừ trường hợp có thỏa thuận, và phải cho phép người tiêu dùng đơn phương chấm dứt dịch vụ theo quy định minh bạch.",
        "Rà soát điều khoản gói dịch vụ định kỳ, tự động gia hạn thuê bao (subscription), thông báo trước khi gia hạn và quy trình hủy dịch vụ, hoàn phí còn lại.",
        "Kiểm tra điều khoản gia hạn tự động trên ứng dụng và hợp đồng cung cấp dịch vụ định kỳ.",
    ),
    make_topic(
        "VN-CM-008", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Bán hàng ngoài trụ sở, bán hàng tận cửa & quyền cân nhắc trong 03 ngày",
        "BVNTD-2023", "bvntd_2023",
        "Luật 59/2010/QH12 (chưa quy định mốc 03 ngày làm việc cân nhắc hủy giao dịch)", "Điều 47, 48 Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
        "Hoạt động bán hàng trực tiếp ngoài địa điểm giao dịch thường xuyên trước đây không cho người tiêu dùng thời gian cân nhắc sau khi ký đơn hàng.",
        "Điều 47 và Điều 48 Luật 19/2023/QH15 quy định với bán hàng không tại địa điểm giao dịch thường xuyên có tổng giá trị trên 10 triệu đồng, phải thông báo UBND cấp xã trước khi tổ chức và người tiêu dùng có quyền đơn phương chấm dứt hợp đồng trong thời hạn 03 ngày làm việc kể từ ngày ký.",
        "Rà soát quy chế bán hàng lưu động, sự kiện giới thiệu sản phẩm, bán hàng tận cửa (mốc 10 triệu đồng) và quyền hủy đơn trong 03 ngày làm việc của khách hàng.",
        "Đảm bảo nhân viên bán hàng ngoài trụ sở xuất trình giấy giới thiệu và thông tin minh bạch giá bán.",
    ),
    make_topic(
        "VN-CM-009", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Thương lượng, hòa giải và trách nhiệm chứng minh khi xảy ra tranh chấp NTD",
        "BVNTD-2023", "bvntd_2023",
        "Điều 30, 31 Luật 59/2010/QH12", "Điều 54, 56, 70 Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
        "Quy trình giải quyết khiếu nại khách hàng cũ thường kéo dài không có mốc thời hạn trả lời rõ ràng và đẩy gánh nặng chứng minh lỗi về phía khách hàng.",
        "Luật 19/2023/QH15 yêu cầu doanh nghiệp tiếp nhận và tiến hành thương lượng với người tiêu dùng trong thời hạn 07 ngày làm việc kể từ ngày nhận yêu cầu; khi khởi kiện, người tiêu dùng không có nghĩa vụ chứng minh lỗi của tổ chức kinh doanh, doanh nghiệp phải tự chứng minh mình không có lỗi.",
        "Rà soát quy trình giải quyết khiếu nại khách hàng (mốc 07 ngày làm việc), lưu trữ bằng chứng giao hàng/bảo hành và quy trình thương lượng, hòa giải tranh chấp.",
        "Xây dựng quy trình lưu bằng chứng giao nhận, hướng dẫn sử dụng và nhật ký CSKH để phòng ngừa tranh chấp.",
    ),
    make_topic(
        "VN-CM-010", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Bán hàng theo chương trình khuyến mại mang tính may rủi (bốc thăm, quay số)",
        "KHUYEN-MAI-2024", "khuyen_mai_2024",
        "Điều 13, 19 Nghị định 81/2018/NĐ-CP", "Nghị định 128/2024/NĐ-CP sửa đổi Điều 13, 19, 21 Nghị định 81/2018",
        "Nhiều chiến dịch marketing tổ chức quay số trúng thưởng, rút thăm may mắn nhưng chưa làm thủ tục đăng ký trước với Sở Công Thương/Bộ Công Thương hoặc chậm nộp 50% giá trị giải thưởng không có người trúng.",
        "Chương trình khuyến mại mang tính may rủi bắt buộc phải đăng ký trước khi thực hiện (trên 1 tỉnh phải đăng ký Bộ Công Thương), công bố kết quả công khai và nộp ngân sách nhà nước 50% giá trị giải thưởng không có người trúng thưởng trong thời hạn quy định.",
        "Rà soát quy chế tổ chức mini-game, quay số trúng thưởng, bốc thăm may mắn, thủ tục đăng ký chương trình khuyến mại và báo cáo kết quả trao thưởng.",
        "Phân biệt rõ mini-game thi tài (không gắn mua hàng) với khuyến mại may rủi phải đăng ký trước.",
    ),
    make_topic(
        "VN-CM-011", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Hạn mức thời gian giảm giá (120 ngày/năm) & niêm yết giá minh bạch",
        "KHUYEN-MAI-2024", "khuyen_mai_2024",
        "Điều 10 Nghị định 81/2018/NĐ-CP", "Điều 10 Nghị định 81/2018/NĐ-CP (sửa đổi bởi NĐ 128/2024)",
        "Một số kênh bán lẻ chạy khuyến mại giảm giá kéo dài quanh năm hoặc nâng giá gốc ảo trước khi giảm giá.",
        "Tổng thời gian thực hiện khuyến mại bằng hình thức giảm giá đối với một loại nhãn hiệu hàng hóa, dịch vụ không được vượt quá 120 ngày trong một năm (không tính các đợt khuyến mại tập trung do Nhà nước phát động), đồng thời cấm giảm giá đối với hàng hóa/dịch vụ do Nhà nước định giá hoặc nâng giá bán rồi giảm giả tạo.",
        "Rà soát lịch chương trình khuyến mại năm (trần 120 ngày giảm giá/nhãn hiệu), quy định niêm yết giá bán trước khuyến mại và danh mục hàng hóa bị cấm khuyến mại.",
        "Kiểm soát lịch khuyến mại trên website, sàn TMĐT và cửa hàng vật lý để không vượt mốc 120 ngày/năm.",
    ),
    make_topic(
        "VN-CM-012", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Quyền và nghĩa vụ trong hợp đồng đại lý, phân phối & nhượng quyền thương mại",
        "HOP-DONG-TM", "ltm_2005",
        "Hợp đồng đại lý chưa quy định rõ quyền sở hữu hàng hóa và thời hạn báo trước chấm dứt", "Điều 166–177 & Điều 284–291 Luật Thương mại 36/2005/QH11",
        "Nhiều mẫu hợp đồng đại lý không phân biệt rõ giữa mua đứt bán đoạn với đại lý thương mại và thiếu thời hạn báo trước tối thiểu khi chấm dứt hợp đồng đại lý.",
        "Điều 177 Luật Thương mại quy định thời hạn hợp đồng đại lý chỉ chấm dứt sau một thời gian hợp lý nhưng không sớm hơn 60 ngày kể từ ngày một bên thông báo bằng văn bản; bên giao đại lý phải bồi thường cho bên đại lý nếu chấm dứt không có lỗi của đại lý (trừ thỏa thuận khác).",
        "Rà soát mẫu hợp đồng đại lý thương mại, nhà phân phối, nhượng quyền thương mại, thời hạn báo trước chấm dứt tối thiểu 60 ngày và chính sách thù lao/bồi thường đại lý.",
        "Phân tách rõ hợp đồng mua bán phân phối (chuyển quyền sở hữu) với hợp đồng đại lý theo Điều 166.",
    ),
    make_topic(
        "VN-CM-013", "commerce_consumer", "Thương mại & Người tiêu dùng",
        "Trách nhiệm giao hàng, kiểm tra hàng hóa và thời hạn khiếu nại thương mại",
        "HOP-DONG-TM", "ltm_2005",
        "Hợp đồng B2B bỏ trống thời hạn khiếu nại chất lượng, số lượng hàng hóa", "Điều 44, 318 Luật Thương mại 36/2005/QH11",
        "Nhiều mẫu hợp đồng mua bán hàng hóa không quy định thời hạn kiểm tra, nghiệm thu và thời hạn khiếu nại về số lượng/chất lượng, gây tranh chấp khi phát hiện hàng lỗi muộn.",
        "Điều 318 Luật Thương mại quy định nếu các bên không có thỏa thuận khác, thời hạn khiếu nại là 03 tháng đối với khiếu nại về số lượng, 06 tháng đối với chất lượng hàng hóa (hoặc 03 tháng kể từ ngày hết bảo hành) và 09 tháng đối với các vi phạm khác kể từ ngày giao hàng.",
        "Rà soát mẫu hợp đồng mua bán hàng hóa, biên bản giao nhận, thời hạn kiểm tra chất lượng và thời hạn khiếu nại thương mại (mốc 03 tháng / 06 tháng / 09 tháng).",
        "Nên quy định rõ thời hạn kiểm tra và thông báo lỗi ngắn hơn trong hợp đồng nếu kinh doanh hàng dễ hỏng.",
    ),

    # ================= 6. IP & CONTRACT (+8 -> 12) =================
    make_topic(
        "VN-IP-005", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Bảo hộ sáng chế, giải pháp hữu ích tạo ra từ nhiệm vụ & thù lao tác giả",
        "SHTT-2022", "shtt_2022",
        "Điều 86, 135 Luật SHTT 50/2005/QH11", "Điều 86, 86a, 135 Luật Sở hữu trí tuệ sửa đổi 07/2022/QH15",
        "Quy chế R&D cũ thường chỉ ghi nhận quyền sở hữu của công ty nhưng bỏ sót nghĩa vụ trả thù lao cho tác giả sáng chế, kiểu dáng công nghiệp theo tỷ lệ tối thiểu luật định.",
        "Điều 135 Luật SHTT quy định nếu không có thỏa thuận khác, chủ sở hữu sáng chế, kiểu dáng công nghiệp phải trả thù lao cho tác giả tối thiểu 10% lợi nhuận trước thuế thu được từ việc sử dụng hoặc 15% tổng số tiền nhận được khi chuyển giao quyền sử dụng (li-xăng).",
        "Rà soát quy chế nghiên cứu phát triển (R&D), đăng ký sáng chế, giải pháp hữu ích và thỏa thuận thù lao tác giả sáng chế (10% lợi nhuận / 15% phí li-xăng) trong hợp đồng lao động.",
        "Cần có thỏa thuận rõ bằng văn bản về chế độ thưởng/thù lao sáng chế để tránh tranh chấp tỷ lệ mặc định.",
    ),
    make_topic(
        "VN-IP-006", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Đăng ký nhãn hiệu, nhãn hiệu âm thanh & chấm dứt hiệu lực do 5 năm không sử dụng",
        "SHTT-2022", "shtt_2022",
        "Điều 72, 95 Luật SHTT 50/2005/QH11", "Điều 72, 95, 117 Luật Sở hữu trí tuệ sửa đổi 07/2022/QH15",
        "Doanh nghiệp thường đăng ký nhãn hiệu xong nhưng không lưu bằng chứng sử dụng thương mại liên tục hoặc sử dụng tên thương hiệu trùng lặp dễ bị hủy bỏ vì dụng ý xấu.",
        "Luật SHTT sửa đổi 07/2022/QH15 bổ sung bảo hộ nhãn hiệu âm thanh, bổ sung căn cứ từ chối/hủy bỏ đăng ký nhãn hiệu với dụng ý xấu (bad faith) và giữ quy định chấm dứt hiệu lực giấy chứng nhận nhãn hiệu nếu không được sử dụng trong 05 năm liên tục không có lý do chính đáng.",
        "Rà soát quy chế quản trị thương hiệu, gia hạn văn bằng bảo hộ nhãn hiệu (10 năm), lưu giữ bằng chứng sử dụng nhãn hiệu trong 05 năm liên tục và kiểm soát quyền dùng logo cho đại lý.",
        "Thiết lập lịch theo dõi hạn gia hạn 10 năm và lưu hóa đơn/bao bì chứng minh việc sử dụng nhãn hiệu.",
    ),
    make_topic(
        "VN-IP-007", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Chuyển nhượng, li-xăng quyền SHTT và sử dụng mã nguồn mở (Open Source)",
        "SHTT-2022", "shtt_2022",
        "Điều 45, 141–148 Luật SHTT 50/2005/QH11", "Điều 45, 141, 148 Luật Sở hữu trí tuệ sửa đổi 07/2022/QH15",
        "Đội ngũ kỹ thuật thường tích hợp thư viện mã nguồn mở (GPL/AGPL) hoặc nhận bàn giao phần mềm từ nhà thầu mà không kiểm tra điều kiện giấy phép và hiệu lực hợp đồng chuyển giao quyền.",
        "Điều 148 Luật SHTT quy định hợp đồng chuyển nhượng quyền sở hữu công nghiệp chỉ có hiệu lực khi đã được đăng ký tại cơ quan quản lý SHTT; việc sử dụng tác phẩm, mã nguồn của bên thứ ba phải tuân thủ đúng phạm vi giấy phép (li-xăng) để tránh rủi ro xâm phạm bản quyền.",
        "Rà soát quy chế sử dụng phần mềm bản quyền, chính sách kiểm duyệt giấy phép mã nguồn mở (OSS/GPL/MIT) và hợp đồng chuyển nhượng, cấp phép (li-xăng) quyền sở hữu trí tuệ.",
        "Yêu cầu kiểm tra danh mục thư viện bên thứ ba trước khi phát hành sản phẩm phần mềm thương mại.",
    ),
    make_topic(
        "VN-IP-008", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Ngoại lệ không xâm phạm bản quyền và trách nhiệm doanh nghiệp trung gian số",
        "SHTT-2022", "shtt_2022",
        "Điều 25 Luật SHTT 50/2005/QH11", "Điều 25, 25a, 198b Luật Sở hữu trí tuệ sửa đổi 07/2022/QH15",
        "Các doanh nghiệp vận hành nền tảng nội dung số, website cho phép người dùng tải lên hình ảnh/video thường thiếu quy trình gỡ bỏ nội dung vi phạm bản quyền theo cơ chế thông báo–gỡ bỏ.",
        "Điều 198b Luật SHTT sửa đổi 2022 quy định cơ chế miễn trừ trách nhiệm pháp lý (safe harbor) cho doanh nghiệp cung cấp dịch vụ trung gian khi có quy trình kỹ thuật gỡ bỏ hoặc ngăn chặn truy cập nội dung xâm phạm quyền tác giả ngay khi nhận được yêu cầu hợp lệ của cơ quan có thẩm quyền.",
        "Rà soát chính sách bản quyền nội dung số, sử dụng hình ảnh/nhạc trong truyền thông nội bộ và quy trình thông báo–gỡ bỏ (Notice & Takedown) nội dung vi phạm bản quyền trên website/ứng dụng.",
        "Kiểm tra bản quyền font chữ, hình ảnh stock và âm nhạc dùng trong video truyền thông doanh nghiệp.",
    ),
    make_topic(
        "VN-IP-009", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Thực hiện hợp đồng khi hoàn cảnh thay đổi cơ bản (Hardship)",
        "HOP-DONG-TM", "blds_2015",
        "Bộ luật Dân sự 33/2005/QH11 (chưa có chế định hoàn cảnh thay đổi cơ bản)", "Điều 420 Bộ luật Dân sự 91/2015/QH13",
        "Các hợp đồng dài hạn (thuê mặt bằng, cung ứng nguyên liệu) chỉ có điều khoản bất khả kháng mà thiếu cơ chế đàm phán lại khi chi phí biến động cực đoan.",
        "Điều 420 Bộ luật Dân sự 2015 cho phép bên có lợi ích bị ảnh hưởng bởi sự thay đổi hoàn cảnh cơ bản (không thể lường trước, tiếp tục thực hiện sẽ gây thiệt hại nghiêm trọng) được quyền yêu cầu đàm phán lại hợp đồng trong thời hạn hợp lý hoặc yêu cầu Tòa án sửa đổi/chấm dứt hợp đồng.",
        "Rà soát mẫu hợp đồng cung ứng dài hạn, hợp đồng thuê mặt bằng về điều khoản điều chỉnh giá và quy trình đàm phán lại khi hoàn cảnh thay đổi cơ bản theo Điều 420 BLDS 2015.",
        "Lưu ý trong thời gian đàm phán lại, các bên vẫn phải tiếp tục thực hiện nghĩa vụ trừ khi có thỏa thuận khác.",
    ),
    make_topic(
        "VN-IP-010", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Lãi suất chậm thanh toán và trần lãi suất vay dân sự (20%/năm)",
        "HOP-DONG-TM", "blds_2015",
        "Điều 476 Bộ luật Dân sự 33/2005/QH11 (150% lãi suất cơ bản NHNN)", "Điều 357, 468 Bộ luật Dân sự 91/2015/QH13 & Điều 306 Luật Thương mại",
        "Nhiều mẫu hợp đồng thương mại hoặc thỏa thuận vay nội bộ vẫn ghi lãi suất phạt chậm trả tính theo lãi suất cơ bản NHNN hoặc vượt quá trần 20%/năm.",
        "Điều 468 BLDS 2015 quy định lãi suất vay theo thỏa thuận không được vượt quá 20%/năm của khoản tiền vay (lãi chậm trả không thỏa thuận bằng 10%/năm theo Điều 357); đối với hợp đồng thương mại, Điều 306 Luật Thương mại tính theo lãi suất nợ quá hạn trung bình trên thị trường.",
        "Rà soát mẫu hợp đồng bán hàng, hợp đồng cho vay nội bộ và điều khoản tính lãi chậm thanh toán (trần 20%/năm theo BLDS 2015 hoặc lãi nợ quá hạn trung bình theo Luật Thương mại).",
        "Ghi rõ căn cứ tính lãi chậm trả để tránh điều khoản bị vô hiệu phần vượt trần lãi suất.",
    ),
    make_topic(
        "VN-IP-011", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Biện pháp bảo đảm thực hiện nghĩa vụ: đặt cọc, ký quỹ và bảo lãnh",
        "HOP-DONG-TM", "blds_2015",
        "Điều 318–373 Bộ luật Dân sự 33/2005/QH11", "Điều 292, 328, 330, 335 Bộ luật Dân sự 91/2015/QH13",
        "Hợp đồng đặt cọc và bảo lãnh cũ thường không quy định rõ điều kiện hoàn cọc, phạt cọc hay phạm vi bảo lãnh dẫn tới khó thu hồi công nợ khi đối tác mất khả năng thanh toán.",
        "Điều 292, 328, 330 và 335 BLDS 2015 chuẩn hóa 09 biện pháp bảo đảm thực hiện nghĩa vụ (gồm đặt cọc, ký quỹ, bảo lãnh, bảo lưu quyền sở hữu, cầm giữ tài sản), quy định rõ hậu quả pháp lý khi từ chối giao kết/thực hiện hợp đồng đặt cọc và trách nhiệm liên đới của bên bảo lãnh.",
        "Rà soát mẫu hợp đồng đặt cọc, bảo lưu quyền sở hữu hàng trả chậm, thư bảo lãnh thanh toán và quy trình xử lý tài sản bảo đảm công nợ.",
        "Đảm bảo thỏa thuận bảo lưu quyền sở hữu được lập thành văn bản riêng hoặc ghi rõ trong hợp đồng mua bán.",
    ),
    make_topic(
        "VN-IP-012", "ip_contract", "Sở hữu trí tuệ & Hợp đồng",
        "Thời hiệu khởi kiện tranh chấp hợp đồng (03 năm dân sự / 02 năm thương mại)",
        "HOP-DONG-TM", "blds_2015",
        "Điều 427 Bộ luật Dân sự 33/2005/QH11 (02 năm dân sự)", "Điều 429 Bộ luật Dân sự 91/2015/QH13 & Điều 319 Luật Thương mại",
        "Quy trình thu hồi công nợ quá hạn ở nhiều doanh nghiệp để nợ kéo dài quá 2–3 năm mà không lập biên bản đối chiếu công nợ xác nhận lại nghĩa vụ, dẫn tới mất quyền khởi kiện.",
        "Điều 429 BLDS 2015 nâng thời hiệu khởi kiện tranh chấp hợp đồng dân sự lên 03 năm kể từ ngày biết quyền lợi bị xâm phạm, trong khi Điều 319 Luật Thương mại giữ mốc 02 năm đối với tranh chấp thương mại; thời hiệu bắt đầu lại khi bên có nghĩa vụ thừa nhận một phần hoặc toàn bộ nghĩa vụ.",
        "Rà soát quy chế quản lý công nợ quá hạn, định kỳ ký biên bản đối chiếu công nợ để bắt đầu lại thời hiệu khởi kiện (mốc 02 năm thương mại / 03 năm dân sự).",
        "Lập cảnh báo tự động đối chiếu công nợ tối thiểu mỗi 6–12 tháng với các khoản nợ quá hạn.",
    ),

    # ================= 7. SAFETY, FIRE & ENVIRONMENT (+8 -> 12) =================
    make_topic(
        "VN-SE-005", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Khai báo, điều tra tai nạn lao động và chế độ bồi thường/trợ cấp TNLĐ",
        "ATVSLD-2015", "atvsld_2015",
        "Điều 142–145 Bộ luật Lao động 2012", "Điều 34, 35, 38 Luật An toàn, vệ sinh lao động 84/2015/QH13",
        "Nhiều quy chế nội bộ chưa quy định quy trình khai báo ngay tai nạn lao động nặng/chết người, lập đoàn điều tra cấp cơ sở và mức bồi thường tối thiểu 1,5 đến 30 tháng lương.",
        "Điều 34, 35 và 38 Luật ATVSLĐ 2015 bắt buộc người sử dụng lao động khai báo kịp thời tai nạn lao động, thanh toán 100% chi phí y tế không thuộc BHYT, trả đủ lương trong thời gian điều trị và bồi thường ít nhất 1,5 tháng lương (suy giảm 5%–10%) đến 30 tháng lương (suy giảm từ 81% hoặc chết).",
        "Rà soát quy trình ứng cứu, khai báo và điều tra tai nạn lao động, bệnh nghề nghiệp, chi trả chi phí y tế và mức bồi thường, trợ cấp tai nạn lao động theo Luật ATVSLĐ.",
        "Phân biệt chế độ bồi thường (không do lỗi của NLĐ) và chế độ trợ cấp (tối thiểu 40% mức bồi thường khi do lỗi NLĐ).",
    ),
    make_topic(
        "VN-SE-006", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Kiểm định máy móc yêu cầu nghiêm ngặt về an toàn và quan trắc môi trường lao động",
        "ATVSLD-2015", "atvsld_2015",
        "Quy chế bảo trì thiết bị cũ chưa tách riêng nhóm thiết bị kiểm định an toàn định kỳ", "Điều 18, 30, 31 Luật An toàn, vệ sinh lao động 84/2015/QH13",
        "Doanh nghiệp vận hành thang máy, xe nâng, nồi hơi, bình chịu áp lực hoặc kho xưởng phát sinh bụi/ồn nhưng chưa lên lịch kiểm định kỹ thuật an toàn và quan trắc môi trường lao động hằng năm.",
        "Điều 18 và Điều 30–31 Luật ATVSLĐ 2015 yêu cầu máy, thiết bị, vật tư có yêu cầu nghiêm ngặt về an toàn phải được kiểm định trước khi đưa vào sử dụng và kiểm định định kỳ; người sử dụng lao động phải tổ chức quan trắc môi trường lao động ít nhất 01 lần/năm đối với yếu tố có hại.",
        "Rà soát quy trình kiểm định kỹ thuật an toàn thiết bị nâng hạ, thang máy, áp lực, cấp phát phương tiện bảo vệ cá nhân (PPE) và quan trắc môi trường lao động hằng năm.",
        "Kiểm tra tem kiểm định còn hạn của thang máy, xe nâng, máy nén khí và báo cáo quan trắc định kỳ.",
    ),
    make_topic(
        "VN-SE-007", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "An toàn điện, sạc xe điện và phòng cháy kho hàng theo Luật PCCC 2024",
        "PCCC-2024", "pccc_2024",
        "Luật PCCC 2001 (chưa có quy định riêng về an toàn lắp đặt, sạc xe điện tập trung)", "Điều 20, 23, 24 Luật PCCC & CNCH 55/2024/QH15",
        "Nội quy nhà xưởng và tòa nhà văn phòng cũ chưa có quy định tách khu vực sạc xe điện, kiểm tra hệ thống điện quá tải và ngăn cháy lan tại khu vực để xe/kho hàng.",
        "Từ 01/07/2025, Luật PCCC & CNCH 55/2024/QH15 bổ sung quy định cụ thể về bảo đảm an toàn điện trong sử dụng, bố trí khu vực sạc xe điện tập trung có giải pháp ngăn cháy, khoảng cách an toàn, lối thoát nạn thông thoáng và trang bị phương tiện chữa cháy phù hợp.",
        "Rà soát nội quy an toàn điện, khu vực đỗ và sạc xe điện trong tòa nhà/nhà xưởng, khoảng cách sắp xếp hàng hóa trong kho và bảo đảm lối thoát nạn theo Luật PCCC 2024.",
        "Kiểm tra khu vực hầm gửi xe/sạc pin lithium và lắp đặt thiết bị ngắt điện tự động phòng quá tải.",
    ),
    make_topic(
        "VN-SE-008", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Thẩm định thiết kế, nghiệm thu PCCC và bảo hiểm cháy nổ bắt buộc",
        "PCCC-2024", "pccc_2024",
        "Điều 15 Luật PCCC 2001 (sửa đổi 2013)", "Điều 17, 18, 23 Luật PCCC & CNCH 55/2024/QH15",
        "Nhiều doanh nghiệp cải tạo văn phòng, mở rộng kho xưởng mà chưa cập nhật hồ sơ thẩm định/nghiệm thu PCCC hoặc để hết hạn hợp đồng bảo hiểm cháy nổ bắt buộc.",
        "Luật PCCC & CNCH 55/2024/QH15 quy định rõ trách nhiệm thẩm định thiết kế, nghiệm thu về PCCC trước khi đưa công trình/kho cải tạo vào sử dụng, duy trì lực lượng PCCC cơ sở, tự kiểm tra định kỳ và mua bảo hiểm cháy, nổ bắt buộc đối với cơ sở có nguy hiểm về cháy, nổ.",
        "Rà soát quy trình cải tạo mặt bằng/kho xưởng (thẩm định & nghiệm thu PCCC), lập đội PCCC cơ sở, thực tập phương án chữa cháy định kỳ và mua bảo hiểm cháy nổ bắt buộc.",
        "Kiểm tra hiệu lực giấy chứng nhận bảo hiểm cháy nổ bắt buộc và hồ sơ theo dõi tự kiểm tra PCCC.",
    ),
    make_topic(
        "VN-SE-009", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Giấy phép môi trường, đăng ký môi trường và đánh giá tác động (ĐTM)",
        "BVMT-2020", "bvmt_2020",
        "Luật Bảo vệ môi trường 55/2014/QH13 (7 loại giấy phép môi trường riêng lẻ)", "Điều 28, 30, 39, 49 Luật Bảo vệ môi trường 72/2020/QH15",
        "Quy trình đầu tư sản xuất cũ vẫn tham chiếu giấy xác nhận hoàn thành công trình BVMT, sổ chủ nguồn thải CTNH và giấy phép xả thải tách rời.",
        "Luật Bảo vệ môi trường 2020 phân loại dự án đầu tư thành 04 nhóm (I, II, III, IV) theo mức độ tác động môi trường, tích hợp các giấy phép thành phần vào một Giấy phép môi trường duy nhất hoặc thủ tục Đăng ký môi trường cấp xã, kèm nghĩa vụ báo cáo công tác bảo vệ môi trường hằng năm.",
        "Rà soát hồ sơ pháp lý môi trường của nhà máy/cơ sở sản xuất: phân nhóm dự án, Giấy phép môi trường, Đăng ký môi trường, quan trắc nước thải/khí thải và báo cáo môi trường năm.",
        "Kiểm tra thời hạn chuyển đổi sang Giấy phép môi trường đối với cơ sở sản xuất đang hoạt động.",
    ),
    make_topic(
        "VN-SE-010", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Trách nhiệm mở rộng của nhà sản xuất, nhập khẩu (EPR) về tái chế bao bì",
        "BVMT-2020", "bvmt_2020",
        "Luật BVMT 55/2014/QH13 (chưa quy định tỷ lệ tái chế bắt buộc và đóng quỹ EPR)", "Điều 54, 55 Luật Bảo vệ môi trường 72/2020/QH15 & NĐ 08/2022",
        "Doanh nghiệp sản xuất hoặc nhập khẩu hàng tiêu dùng, bao bì, pin, thiết bị điện tử trước đây chưa có quy trình kê khai khối lượng bao bì và thực hiện nghĩa vụ tái chế.",
        "Điều 54 và Điều 55 Luật BVMT 2020 quy định tổ chức sản xuất, nhập khẩu sản phẩm, bao bì có giá trị tái chế (từ 01/01/2024 cho bao bì/pin/dầu nhớt/săm lốp; từ 01/01/2025 cho điện–điện tử) phải tổ chức tái chế theo tỷ lệ bắt buộc hoặc đóng góp tài chính vào Quỹ Bảo vệ môi trường Việt Nam (EPR).",
        "Rà soát quy trình kê khai khối lượng bao bì, sản phẩm điện tử/pin sản xuất hoặc nhập khẩu và thực hiện trách nhiệm tái chế bắt buộc (EPR) hằng năm.",
        "Kiểm tra doanh thu/giá trị nhập khẩu miễn trừ EPR theo Nghị định 08/2022/NĐ-CP và Nghị định 05/2025/NĐ-CP.",
    ),
    make_topic(
        "VN-SE-011", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Kiểm kê khí nhà kính và lộ trình giảm nhẹ phát thải carbon",
        "BVMT-2020", "bvmt_2020",
        "Luật BVMT 55/2014/QH13 (chưa bắt buộc kiểm kê khí nhà kính cấp cơ sở)", "Điều 91, 92 Luật Bảo vệ môi trường 72/2020/QH15 & NĐ 06/2022",
        "Các nhà máy, cơ sở tiêu thụ năng lượng lớn chưa xây dựng quy trình thu thập số liệu tiêu thụ điện, nhiên liệu phục vụ kiểm kê khí nhà kính định kỳ.",
        "Điều 91 Luật BVMT 2020 và Nghị định 06/2022/NĐ-CP yêu cầu cơ sở phát thải lớn thuộc danh mục Thủ tướng ban hành phải tổ chức kiểm kê khí nhà kính định kỳ 02 năm một lần, xây dựng kế hoạch giảm nhẹ phát thải và nộp báo cáo kiểm kê thẩm định theo lộ trình chuẩn bị thị trường carbon.",
        "Rà soát quy trình quản lý năng lượng, thu thập dữ liệu phát thải, kiểm kê khí nhà kính cấp cơ sở và lập kế hoạch giảm phát thải carbon theo Nghị định 06/2022.",
        "Đối chiếu cơ sở sản xuất/tòa nhà với danh mục cơ sở phải kiểm kê khí nhà kính mới nhất.",
    ),
    make_topic(
        "VN-SE-012", "safety_env", "ATVSLĐ, PCCC & Môi trường",
        "Cơ chế tố cáo nội bộ (Whistleblowing), kiểm soát quà tặng & xung đột lợi ích",
        "PCTN-2018", "pctn_2018",
        "Luật Phòng, chống tham nhũng 55/2005/QH11 (chỉ áp dụng khu vực nhà nước)", "Điều 78, 79, 80 Luật Phòng, chống tham nhũng 36/2018/QH14",
        "Nhiều doanh nghiệp ngoài khu vực nhà nước chưa xây dựng kênh tiếp nhận phản ánh ẩn danh, quy định trần giá trị quà tặng đối tác và bảo vệ người tố cáo sai phạm nội bộ.",
        "Điều 78–80 Luật Phòng, chống tham nhũng 2018 mở rộng sang doanh nghiệp, tổ chức khu vực ngoài nhà nước (đặc biệt công ty đại chúng, tổ chức tín dụng), yêu cầu ban hành quy tắc đạo đức kinh doanh, quy tắc kiểm soát xung đột lợi ích, cơ chế kiểm soát nội bộ và bảo vệ người phản ánh hành vi tham ô, nhận hối lộ.",
        "Rà soát quy tắc đạo đức kinh doanh, chính sách nhận quà tặng/chiêu đãi từ nhà cung cấp, kênh tố cáo sai phạm nội bộ (whistleblowing) và bảo vệ người tố cáo.",
        "Kết hợp đồng bộ với quy chế kiểm soát xung đột lợi ích khi lựa chọn nhà thầu và giao dịch bên liên quan.",
    ),
]


def main() -> None:
    existing = [
        json.loads(line)
        for line in CURRENT_PATH.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    existing_ids = {r["id"] for r in existing}
    added = [t for t in NEW_TOPICS if t["id"] not in existing_ids]
    merged = existing + added

    CURRENT_PATH.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in merged),
        encoding="utf-8",
    )

    counts = Counter(r.get("domain", "labor") for r in merged)
    meta = json.loads(META_PATH.read_text(encoding="utf-8-sig"))
    meta["category_count"] = len(merged)
    meta["scope"] = (
        f"{len(merged)} chủ đề cân đối thuộc 8 lĩnh vực "
        "(Lao động & Nhân sự, Thuế, Kế toán & Hóa đơn, Doanh nghiệp & Quản trị, "
        "Dữ liệu & An toàn thông tin, Đấu thầu, Mua sắm & Đầu tư, "
        "Thương mại & Người tiêu dùng, Sở hữu trí tuệ & Hợp đồng, "
        "ATVSLĐ, PCCC & Môi trường); không phải toàn bộ hệ thống pháp luật."
    )
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Updated master catalog: {len(existing)} -> {len(merged)} topics (+{len(added)} new).")
    for dom, cnt in counts.most_common():
        print(f"  - {dom:24s}: {cnt}")

    # Sync all non-qrels workspaces
    targets = [ROOT / "data" / "public_hr_corpus"]
    ws_root = ROOT / "data" / "app_workspaces"
    if ws_root.is_dir():
        for child in sorted(ws_root.iterdir()):
            if child.is_dir() and not (child / "qrels.json").exists() and (child / "changes.jsonl").exists():
                targets.append(child)
    for folder in targets:
        res = apply_to_dataset(ROOT, folder)
        print(f"  Synced {folder.name}: {res['categories']} topics, {res['pairs']} pairs (preserved {res['preserved_reviews']} manual reviews)")


if __name__ == "__main__":
    main()
