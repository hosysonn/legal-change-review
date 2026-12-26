"""Generate a realistic Before (v1_2020) vs After (v2_2026) DOCX pair with structured tables for Version Diff demo."""
from __future__ import annotations

from pathlib import Path
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "sample_test_docs" / "demo_version_diff"


def _add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    for idx, h in enumerate(headers):
        tbl.rows[0].cells[idx].text = h
    for r_idx, row in enumerate(rows, 1):
        for c_idx, val in enumerate(row):
            tbl.rows[r_idx].cells[c_idx].text = val


def build_v1() -> Path:
    doc = Document()
    doc.add_heading("NỘI QUY LAO ĐỘNG & QUY CHẾ TUÂN THỦ CÔNG TY ABC (PHIÊN BẢN 2020)", level=1)

    doc.add_heading("CHƯƠNG I. HỢP ĐỒNG LAO ĐỘNG VÀ THỜI GIỜ LÀM VIỆC", level=2)
    doc.add_paragraph(
        "Điều 4. Loại hợp đồng lao động: Công ty áp dụng 03 loại hợp đồng gồm hợp đồng không xác định thời hạn, "
        "hợp đồng xác định thời hạn và hợp đồng mùa vụ dưới 12 tháng đối với lao động thời vụ."
    )
    doc.add_paragraph(
        "Điều 8. Đơn phương chấm dứt hợp đồng: Nhân viên ký HĐLĐ xác định thời hạn muốn nghỉ việc trước hạn phải "
        "trình bày lý do chính đáng được Trưởng bộ phận duyệt và báo trước ít nhất 30 ngày."
    )
    doc.add_heading("Mục 2. Bảng chế độ nghỉ lễ, làm thêm giờ và thử việc (2020)", level=3)
    _add_table(
        doc,
        ["Chế độ áp dụng", "Quy định nội quy hiện tại", "Ghi chú"],
        [
            ["Nghỉ lễ Quốc khánh", "01 ngày (ngày 02/9 dương lịch), hưởng nguyên lương", "Áp dụng toàn công ty"],
            ["Làm thêm giờ (OT)", "Tối đa 30 giờ/tháng và 200 giờ/năm", "Cần có phiếu đăng ký OT"],
            ["Thời gian thử việc vị trí Quản lý", "Không quá 60 ngày", "Hưởng 85% lương chính thức"],
        ],
    )

    doc.add_heading("CHƯƠNG II. TÀI CHÍNH, DỮ LIỆU CÁ NHÂN VÀ MÔI TRƯỜNG", level=2)
    doc.add_paragraph(
        "Điều 15. Thanh toán và khấu trừ thuế GTGT: Các khoản mua hàng hóa, dịch vụ đầu vào có giá trị dưới "
        "20 triệu đồng được phép chi trực tiếp bằng tiền mặt và vẫn hạch toán khấu trừ thuế GTGT đầu vào."
    )
    doc.add_paragraph(
        "Điều 18. Chuyển dữ liệu cá nhân & DPIA: Hồ sơ nhân sự và thông tin khách hàng được sao lưu sang máy chủ "
        "nước ngoài của đối tác mà không cần lập DPIA; nhân viên mặc định đồng ý khi ký hợp đồng."
    )
    doc.add_paragraph(
        "Điều 22. Phạt vi phạm hợp đồng thương mại: Bên cung cấp giao hàng chậm phải chịu mức phạt vi phạm 15% "
        "giá trị hợp đồng và không bị giới hạn theo trần luật thương mại."
    )
    doc.add_paragraph(
        "Điều 25. Thu gom rác thải tại cơ sở: Rác sinh hoạt, bao bì tái chế và pin hỏng, giẻ lau dầu nhớt được "
        "gom chung vào một thùng chứa lớn để xe rác thu gom cuối ngày."
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "Noi_quy_Cong_ty_ABC_v1_2020.docx"
    doc.save(path)
    return path


def build_v2() -> Path:
    doc = Document()
    doc.add_heading("NỘI QUY LAO ĐỘNG & QUY CHẾ TUÂN THỦ CÔNG TY ABC (PHIÊN BẢN CẬP NHẬT 2026)", level=1)

    doc.add_heading("CHƯƠNG I. HỢP ĐỒNG LAO ĐỘNG VÀ THỜI GIỜ LÀM VIỆC", level=2)
    doc.add_paragraph(
        "Điều 4. Loại hợp đồng lao động: Công ty chỉ giao kết 02 loại hợp đồng là hợp đồng không xác định thời hạn "
        "và hợp đồng xác định thời hạn tối đa 36 tháng theo Bộ luật Lao động hợp nhất 18/VBHN-VPQH (đã bỏ hợp đồng mùa vụ)."
    )
    doc.add_paragraph(
        "Điều 8. Đơn phương chấm dứt hợp đồng: Người lao động có quyền đơn phương chấm dứt HĐLĐ không cần nêu lý do, "
        "chỉ cần bảo đảm thời hạn báo trước 45 ngày (HĐ không xác định thời hạn) hoặc 30 ngày (HĐ xác định thời hạn 12–36 tháng)."
    )
    doc.add_heading("Mục 2. Bảng chế độ nghỉ lễ, làm thêm giờ và thử việc (Cập nhật 2026)", level=3)
    _add_table(
        doc,
        ["Chế độ áp dụng", "Quy định nội quy 2026", "Ghi chú"],
        [
            ["Nghỉ lễ Quốc khánh", "02 ngày (ngày 02/9 dương lịch và 01 ngày liền kề trước hoặc sau), hưởng nguyên lương", "Đã cập nhật Điều 112 BLLĐ"],
            ["Làm thêm giờ (OT)", "Tối đa 40 giờ/tháng và 200 giờ/năm (300 giờ đối với ngành nghề đặc thù)", "Đã cập nhật Điều 107 BLLĐ"],
            ["Thời gian thử việc vị trí Quản lý", "Không quá 180 ngày theo Luật Doanh nghiệp", "Đã cập nhật Điều 25 BLLĐ"],
        ],
    )

    doc.add_heading("CHƯƠNG II. TÀI CHÍNH, DỮ LIỆU CÁ NHÂN VÀ MÔI TRƯỜNG", level=2)
    doc.add_paragraph(
        "Điều 15. Thanh toán và khấu trừ thuế GTGT: Mọi khoản mua hàng hóa, dịch vụ đầu vào đều ưu tiên thanh toán "
        "chuyển khoản không dùng tiền mặt có chứng từ ngân hàng theo Điều 14 Luật Thuế GTGT 48/2024/QH15."
    )
    # Intentionally keep 2 unresolved issues in v2 so Version Diff clearly shows Resolved vs Persisting!
    doc.add_paragraph(
        "Điều 18. Chuyển dữ liệu cá nhân & DPIA: Hồ sơ nhân sự và thông tin khách hàng hiện vẫn sao lưu sang máy chủ "
        "nước ngoài mà chưa lập hồ sơ đánh giá tác động (DPIA) — dự kiến hoàn thiện trong quý sau."
    )
    doc.add_paragraph(
        "Điều 22. Phạt vi phạm hợp đồng thương mại: Mức phạt vi phạm hợp đồng thương mại tuân thủ mức trần tối đa 08% "
        "giá trị phần nghĩa vụ hợp đồng bị vi phạm theo Điều 301 Luật Thương mại."
    )
    doc.add_paragraph(
        "Điều 25. Thu gom rác thải tại cơ sở: Xưởng bảo trì vẫn chưa phân loại rác tại nguồn thành 03 nhóm và chưa có "
        "kho lưu giữ riêng chất thải nguy hại theo Luật Bảo vệ môi trường."
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "Noi_quy_Cong_ty_ABC_v2_2026_Cap_nhat.docx"
    doc.save(path)
    return path


def main() -> None:
    p1 = build_v1()
    p2 = build_v2()
    print("Generated demo Version Diff DOCX pair (with structured tables):")
    print("  v1:", p1)
    print("  v2:", p2)


if __name__ == "__main__":
    main()
