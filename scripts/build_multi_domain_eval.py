"""Build a controlled, transparent 8-domain evaluation dataset (16 changes, 48 passages, qrels.json).

All 16 legal changes are drawn from data/legal_catalog/current.jsonl (2 per domain across all 8 domains).
Corporate policy passages are synthetic (synthetic=True) and explicitly designed to test:
  1) Direct / abbreviated corporate prose (HĐLĐ, OT, HĐĐT, DPIA, NDA, PCCC, CTNH, HSMT)
  2) Indirect / paraphrased Vietnamese wording where pure keyword matching struggles
  3) Hard lexical distractors sharing generic legal/HR terms without matching the obligation
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILE = ROOT / "data" / "legal_catalog" / "current.jsonl"
OUT_DIR = ROOT / "data" / "multi_domain_eval"

SELECTED_IDS = [
    # 1. Labor (2)
    "VN-HR-001",    # Nghỉ lễ Quốc khánh
    "VN-HR-002",    # Người lao động đơn phương chấm dứt hợp đồng
    # 2. Tax & Accounting (2)
    "VN-TAX-001",   # Hóa đơn điện tử và thời điểm lập hóa đơn
    "VN-TAX-002",   # Khấu trừ thuế GTGT và thanh toán không dùng tiền mặt
    # 3. Data & Cyber (2)
    "VN-DATA-001",  # Đánh giá tác động & chuyển dữ liệu cá nhân ra nước ngoài
    "VN-DATA-002",  # Ứng cứu & thông báo sự cố lộ lọt dữ liệu cá nhân (72h)
    # 4. Corporate Governance (2)
    "VN-CORP-001",  # Thẩm quyền đại diện theo pháp luật & quản lý con dấu
    "VN-CORP-002",  # Phê duyệt giao dịch với bên liên quan & xung đột lợi ích
    # 5. Commerce & Consumer (2)
    "VN-CM-001",    # Bảo vệ thông tin người tiêu dùng & điều khoản hợp đồng mẫu
    "VN-CM-003",    # Hạn mức khuyến mại (50%) & thông báo chương trình khuyến mại
    # 6. IP & Contract (2)
    "VN-IP-001",    # Quyền tác giả, mã nguồn & sản phẩm sáng tạo của nhân viên
    "VN-IP-003",    # Mức phạt vi phạm hợp đồng (trần 8%) & bồi thường thiệt hại
    # 7. Safety & Environment (2)
    "VN-SE-002",    # Phòng cháy, chữa cháy & cứu nạn, cứu hộ
    "VN-SE-003",    # Phân loại chất thải tại nguồn & quản lý chất thải nguy hại
    # 8. Procurement & Investment (2)
    "VN-PROC-001",  # Quy trình đấu thầu, chỉ định thầu & đấu thầu qua mạng
    "VN-PROC-003",  # Bảo lãnh thực hiện hợp đồng (2%-10%) & nghiệm thu thanh toán
]

PASSAGES = [
    # --- Labor: VN-HR-001 (Nghỉ lễ Quốc khánh) ---
    ("MD-01", "Noi_quy_lao_dong_2020", "CHƯƠNG II. THỜI GIỜ NGHỈ NGƠI",
     "Điều 9. Lịch nghỉ lễ hằng năm: Toàn thể nhân viên được nghỉ hưởng nguyên lương dịp mùng 2 tháng 9 một ngày duy nhất; trường hợp đi làm vào dịp này được tính phụ cấp theo bảng công.",
     ["VN-HR-001"]),
    ("MD-02", "Quy_che_cham_cong_2020", "Mục 3. Chấm công kỳ lễ",
     "Bộ phận tiền lương khóa bảng công kỳ lễ đầu tháng Chín trên cơ sở một ngày nghỉ chính thức; nhân sự muốn nghỉ thêm ngày liền trước hoặc liền sau phải đăng ký trừ phép năm.",
     ["VN-HR-001"]),
    # --- Labor: VN-HR-002 (NLĐ đơn phương chấm dứt HĐLĐ) ---
    ("MD-03", "Noi_quy_lao_dong_2020", "CHƯƠNG III. CHẤM DỨT QUAN HỆ LÀM VIỆC",
     "Điều 14. Thủ tục xin nghỉ việc: Nhân viên ký HĐLĐ xác định thời hạn muốn thôi việc trước hạn phải trình bày lý do chính đáng được Trưởng phòng phê duyệt và báo trước ít nhất 30 ngày.",
     ["VN-HR-002"]),
    ("MD-04", "So_tay_nhan_su_2020", "Mục 5. Quy trình bàn giao nghỉ việc",
     "Cán bộ nhân viên tự ý nghỉ ngang không nêu lý do hoàn cảnh gia đình hoặc sức khỏe sẽ bị coi là bỏ việc trái quy định và không được thanh toán trợ cấp bàn giao.",
     ["VN-HR-002"]),
    # --- Tax: VN-TAX-001 (Hóa đơn điện tử & thời điểm lập) ---
    ("MD-05", "Quy_che_tai_chinh_2021", "CHƯƠNG II. CHỨNG TỪ BÁN HÀNG",
     "Điều 6. Xuất chứng từ bán hàng: Kế toán bán hàng tổng hợp danh sách đơn hàng đã giao trong tháng và lập HĐĐT gộp một lần vào ngày cuối cùng của tháng để thuận tiện hạch toán.",
     ["VN-TAX-001"]),
    ("MD-06", "Quy_trinh_ke_toan_2021", "Mục 2. Lập hóa đơn dịch vụ",
     "Khi hoàn tất bàn giao dịch vụ hoặc nhận tiền ứng trước của khách hàng, nhân viên kế toán chỉ phát hành chứng từ thu tiền khi khách hàng có yêu cầu lấy hóa đơn giá trị gia tăng.",
     ["VN-TAX-001"]),
    # --- Tax: VN-TAX-002 (Khấu trừ thuế GTGT & thanh toán không dùng tiền mặt) ---
    ("MD-07", "Quy_che_tai_chinh_2021", "CHƯƠNG III. THANH TOÁN CHI PHÍ",
     "Điều 11. Thanh toán nhà cung cấp: Các khoản mua vật tư, dịch vụ đầu vào có giá trị dưới 20 triệu đồng được phép chi trực tiếp bằng tiền mặt từ quỹ công ty và vẫn hạch toán khấu trừ GTGT đầu vào.",
     ["VN-TAX-002"]),
    ("MD-08", "Huong_dan_tam_ung_2021", "Mục 4. Hoàn ứng mua sắm",
     "Nhân viên đi công tác mua thiết bị văn phòng thanh toán tiền mặt tại cửa hàng chỉ cần nộp lại biên lai và hóa đơn đỏ là đủ hồ sơ kê khai hoàn thuế đầu vào.",
     ["VN-TAX-002"]),
    # --- Data: VN-DATA-001 (DPIA & chuyển dữ liệu cá nhân ra nước ngoài) ---
    ("MD-09", "Chinh_sach_CNTT_2022", "CHƯƠNG II. HẠ TẦNG LƯU TRỮ ĐÁM MÂY",
     "Điều 7. Đồng bộ hồ sơ lên máy chủ khu vực: Dữ liệu hồ sơ nhân sự và thông tin khách hàng được sao lưu hằng đêm sang trung tâm dữ liệu đặt tại Singapore của tập đoàn mà không cần lập hồ sơ báo cáo cơ quan quản lý.",
     ["VN-DATA-001"]),
    ("MD-10", "Quy_trinh_van_hanh_CRM", "Mục 3. Chia sẻ dữ liệu đối tác nước ngoài",
     "Phòng Marketing được phép xuất danh sách số điện thoại, email khách hàng gửi cho đối tác phân tích tại nước ngoài ngay sau khi ký biên bản thỏa thuận nội bộ, không cần lập DPIA.",
     ["VN-DATA-001"]),
    # --- Data: VN-DATA-002 (Sự cố lộ lọt dữ liệu 72h) ---
    ("MD-11", "Quy_trinh_ATTT_2022", "CHƯƠNG IV. XỬ LÝ SỰ CỐ AN NINH MẠNG",
     "Điều 15. Báo cáo rò rỉ thông tin: Khi phát hiện hệ thống bị xâm nhập làm lộ danh sách tài khoản người dùng, tổ kỹ thuật khắc phục nội bộ và tổng hợp báo cáo định kỳ cuối tháng gửi Ban Giám đốc.",
     ["VN-DATA-002"]),
    ("MD-12", "So_tay_ung_cuu_IT", "Mục 6. Quy trình xử lý rò rỉ hồ sơ",
     "Trong vòng 10 ngày làm việc kể từ khi xác minh xong sự cố thất thoát dữ liệu khách hàng, bộ phận IT mới gửi thông báo bằng văn bản cho cơ quan chức năng.",
     ["VN-DATA-002"]),
    # --- Corporate: VN-CORP-001 (Người đại diện theo pháp luật & con dấu) ---
    ("MD-13", "Dieu_le_cong_ty_2019", "CHƯƠNG III. TỔ CHỨC QUẢN LÝ",
     "Điều 18. Quản lý dấu công ty: Trước khi đưa con dấu mới vào sử dụng, Văn phòng phải làm thủ tục thông báo mẫu dấu lên Cổng thông tin đăng ký doanh nghiệp và đăng ký số lượng dấu với cơ quan công an.",
     ["VN-CORP-001"]),
    ("MD-14", "Quy_che_van_thu_2019", "Mục 2. Đóng dấu văn bản",
     "Công ty chỉ duy nhất một Tổng Giám đốc làm người đại diện ký kết giấy tờ và sử dụng một con dấu tròn bằng mực đỏ; mọi văn bản điện tử bắt buộc phải in ra đóng dấu ướt mới có giá trị.",
     ["VN-CORP-001"]),
    # --- Corporate: VN-CORP-002 (Giao dịch bên liên quan) ---
    ("MD-15", "Dieu_le_cong_ty_2019", "CHƯƠNG IV. HỢP ĐỒNG VÀ GIAO DỊCH",
     "Điều 26. Ký hợp đồng với công ty của cổ đông: Tổng Giám đốc có toàn quyền quyết định ký hợp đồng thuê mặt bằng hoặc mua hàng từ công ty do thành viên HĐQT làm chủ mà không cần trình cổ đông biểu quyết.",
     ["VN-CORP-002"]),
    ("MD-16", "Quy_che_mua_hang_noi_bo", "Mục 5. Nhà cung cấp là người thân quản lý",
     "Các giao dịch cung cấp dịch vụ giữa doanh nghiệp với người nhà của Giám đốc không yêu cầu công khai lợi ích liên quan hay loại trừ quyền biểu quyết tại cuộc họp HĐQT.",
     ["VN-CORP-002"]),
    # --- Commerce: VN-CM-001 (Bảo vệ thông tin NTD & hợp đồng mẫu) ---
    ("MD-17", "Chinh_sach_ban_hang_2021", "CHƯƠNG II. QUYỀN LỢI KHÁCH HÀNG",
     "Điều 5. Điều khoản chuẩn bán lẻ: Khi mua sản phẩm, khách hàng mặc định đồng ý cho doanh nghiệp sử dụng lịch sử mua sắm cho các bên thứ ba tiếp thị; công ty có quyền đơn phương sửa đổi điều kiện giao dịch bất cứ lúc nào mà không cần báo trước.",
     ["VN-CM-001"]),
    ("MD-18", "Mau_dieu_khoan_dich_vu", "Mục 7. Giới hạn trách nhiệm",
     "Trong mọi trường hợp hàng hóa gặp lỗi kỹ thuật, trách nhiệm bồi thường của bên bán được loại trừ hoàn toàn và khách hàng không có quyền yêu cầu giải thích điều khoản in sẵn.",
     ["VN-CM-001"]),
    # --- Commerce: VN-CM-003 (Hạn mức khuyến mại 50% & thông báo) ---
    ("MD-19", "Quy_che_Marketing_2021", "CHƯƠNG III. CHƯƠNG TRÌNH GIẢM GIÁ",
     "Điều 12. Chương trình xả kho kích cầu: Phòng Kinh doanh được chủ động tung đợt giảm giá sâu 70% đến 80% giá niêm yết vào cuối quý mà không cần đăng ký hay thông báo với Sở Công Thương.",
     ["VN-CM-003"]),
    ("MD-20", "Huong_dan_khuyen_mai_2021", "Mục 2. Tặng quà và chiết khấu",
     "Tổng giá trị hàng hóa tặng kèm hoặc phiếu giảm giá cho mỗi sản phẩm có thể vượt quá một nửa giá bán lẻ trước thời điểm khuyến mại đối với mọi chương trình bán hàng thông thường.",
     ["VN-CM-003"]),
    # --- IP: VN-IP-001 (Quyền tác giả, mã nguồn của nhân viên) ---
    ("MD-21", "Noi_quy_ky_thuat_2020", "CHƯƠNG II. TÀI SẢN CÔNG NGHỆ",
     "Điều 8. Sản phẩm phần mềm do lập trình viên viết: Toàn bộ mã nguồn, thuật toán và tài liệu thiết kế được kỹ sư tạo ra trong giờ làm việc thuộc quyền sở hữu chung; nhân viên có thể mang sang dự án cá nhân nếu chưa ký phụ lục chuyển nhượng riêng.",
     ["VN-IP-001"]),
    ("MD-22", "Quy_che_RD_2020", "Mục 4. Quyền nhân thân và tài sản trí tuệ",
     "Công ty không cần thỏa thuận bằng văn bản về quyền công bố hay quyền tài sản đối với phần mềm nội bộ do cộng tác viên và nhân viên phát triển theo nhiệm vụ được giao.",
     ["VN-IP-001"]),
    # --- IP: VN-IP-003 (Trần phạt vi phạm hợp đồng 8%) ---
    ("MD-23", "Mau_hop_dong_thuong_mai", "CHƯƠNG V. CHẾ TÀI VI PHẠM",
     "Điều 19. Phạt chậm tiến độ: Nếu bên cung cấp giao hàng trễ quá 05 ngày, bên vi phạm phải chịu mức phạt hợp đồng bằng 20% tổng giá trị hợp đồng thương mại đã ký.",
     ["VN-IP-003"]),
    ("MD-24", "Quy_che_hop_dong_2020", "Mục 6. Bồi thường và tiền phạt",
     "Mọi hợp đồng mua bán hàng hóa B2B của công ty đều áp dụng mức phạt vi phạm cố định 15% giá trị phần nghĩa vụ bị vi phạm mà không bị giới hạn mức trần theo luật thương mại.",
     ["VN-IP-003"]),
    # --- Safety & Env: VN-SE-002 (PCCC & CNCH) ---
    ("MD-25", "Noi_quy_nha_xuong_2020", "CHƯƠNG IV. AN TOÀN CHÁY NỔ",
     "Điều 21. Kiểm tra thiết bị chữa cháy: Kho hàng chỉ kiểm tra bình cứu hỏa khi có đoàn thanh tra báo trước; nhân viên mới vào xưởng không bắt buộc tập huấn phương án thoát nạn và cứu nạn cứu hộ.",
     ["VN-SE-002"]),
    ("MD-26", "Quy_trinh_van_hanh_kho", "Mục 3. Lối thoát hiểm và hệ thống báo cháy",
     "Khu vực hành lang thoát hiểm tầng 1 được tận dụng xếp tạm thùng carton trong mùa cao điểm giao hàng; hệ thống chuông báo cháy và phương tiện PCCC bảo trì 2 năm một lần.",
     ["VN-SE-002"]),
    # --- Safety & Env: VN-SE-003 (Phân loại rác 3 nhóm & CTNH) ---
    ("MD-27", "Noi_quy_nha_xuong_2020", "CHƯƠNG V. VỆ SINH MÔI TRƯỜNG",
     "Điều 24. Thu gom rác thải sản xuất: Rác sinh hoạt văn phòng, bao bì tái chế và giẻ lau dính dầu nhớt, pin ắc quy hỏng được gom chung vào một thùng chứa lớn để xe rác dân lập thu gom cuối ngày.",
     ["VN-SE-003"]),
    ("MD-28", "Quy_trinh_quan_ly_moi_truong", "Mục 2. Lưu giữ dầu thải và hóa chất",
     "Xưởng bảo trì bàn giao bóng đèn huỳnh quang thải, mực in và dung môi hóa chất cho cơ sở thu mua phế liệu gần khu công nghiệp mà không cần chứng từ bàn giao CTNH.",
     ["VN-SE-003"]),
    # --- Procurement: VN-PROC-001 (Đấu thầu & đấu thầu qua mạng) ---
    ("MD-29", "Quy_che_mua_sam_2021", "CHƯƠNG II. LỰA CHỌN NHÀ THẦU",
     "Điều 9. Hình thức chào thầu: Tất cả gói thầu mua sắm thiết bị có giá trị trên 500 triệu đồng được tổ chức nhận hồ sơ giấy trực tiếp tại văn phòng và ưu tiên chỉ định nhà thầu quen mà không đăng tải HSMT lên hệ thống mạng đấu thầu quốc gia.",
     ["VN-PROC-001"]),
    ("MD-30", "Huong_dan_dau_thau_2021", "Mục 3. Mở thầu và đánh giá hồ sơ",
     "Tổ mua sắm gửi thư mời trực tiếp tới 2 đơn vị thân thiết để chốt giá nhanh, bỏ qua bước công khai kế hoạch lựa chọn nhà thầu và nộp hồ sơ trực tuyến.",
     ["VN-PROC-001"]),
    # --- Procurement: VN-PROC-003 (Bảo lãnh thực hiện hợp đồng 2%-10%) ---
    ("MD-31", "Quy_che_mua_sam_2021", "CHƯƠNG IV. NGHIỆM THU VÀ BẢO ĐẢM HỢP ĐỒNG",
     "Điều 17. Tiền ký quỹ thực hiện gói thầu: Nhà thầu trúng thầu phải nộp bảo lãnh ngân hàng tương đương 25% tổng giá trị gói thầu và chỉ được giải tỏa sau 3 năm kể từ ngày nghiệm thu.",
     ["VN-PROC-003"]),
    ("MD-32", "Mau_hop_dong_mua_sam", "Mục 5. Điều kiện bảo lãnh và thanh toán",
     "Đối với gói thầu cung cấp dịch vụ tư vấn và hàng hóa giá trị lớn, bên mua giữ lại 20% tiền đặt cọc bảo đảm thực hiện hợp đồng và tự động tịch thu ngay khi có tranh chấp chưa xác minh.",
     ["VN-PROC-003"]),

    # --- 16 HARD LEXICAL DISTRACTORS (irrelevant to all 16 changes, sharing common words!) ---
    ("MD-33", "Noi_quy_lao_dong_2020", "CHƯƠNG II. THỜI GIỜ LÀM VIỆC",
     "Điều 7. Nghỉ Tết Dương lịch và Giỗ Tổ Hùng Vương: Toàn thể nhân viên được nghỉ hưởng nguyên lương ngày mùng 1 tháng 1 dương lịch và ngày mùng 10 tháng 3 âm lịch theo lịch chung của Nhà nước.",
     []),
    ("MD-34", "Noi_quy_lao_dong_2020", "CHƯƠNG I. QUY ĐỊNH CHUNG",
     "Điều 3. Trang phục và tác phong công sở: Nhân viên mặc đồng phục công ty vào thứ Hai và thứ Năm hằng tuần, đeo thẻ nhân viên khi ra vào tòa nhà văn phòng.",
     []),
    ("MD-35", "So_tay_nhan_su_2020", "Mục 2. Chế độ ăn trưa và gửi xe",
     "Công ty hỗ trợ phụ cấp cơm trưa 40.000 đồng mỗi ngày làm việc thực tế và thanh toán vé gửi xe máy hằng tháng qua tài khoản lương của nhân viên.",
     []),
    ("MD-36", "Quy_che_tai_chinh_2021", "CHƯƠNG I. TẠM ỨNG CÔNG TÁC PHÍ",
     "Điều 4. Định mức lưu trú công tác: Nhân viên đi công tác ngoại tỉnh được thanh toán tiền phòng khách sạn tối đa 1.200.000 đồng mỗi đêm theo định mức chức danh.",
     []),
    ("MD-37", "Quy_che_tai_chinh_2021", "CHƯƠNG IV. QUỸ PHÚC LỢI",
     "Điều 16. Thăm hỏi ốm đau và hiếu hỉ: Công đoàn công ty trích quỹ phúc lợi tặng quà sinh nhật, thăm hỏi nhân viên nằm viện và mừng cưới theo khung chi tiêu nội bộ.",
     []),
    ("MD-38", "Chinh_sach_CNTT_2022", "CHƯƠNG I. CẤP PHÁT THIẾT BỊ",
     "Điều 2. Quản lý máy tính xách tay: Nhân viên mới nhận việc được bàn giao một máy tính xách tay kèm sạc và chuột; khi bàn giao thiết bị phải ký biên bản kiểm kê tài sản IT.",
     []),
    ("MD-39", "Chinh_sach_CNTT_2022", "CHƯƠNG III. ĐẶT MẬT KHẨU",
     "Điều 10. Quy chuẩn mật khẩu nội bộ: Mật khẩu đăng nhập email và wifi văn phòng phải dài tối thiểu 12 ký tự, bao gồm chữ hoa, chữ thường, chữ số và thay đổi định kỳ mỗi 90 ngày.",
     []),
    ("MD-40", "Dieu_le_cong_ty_2019", "CHƯƠNG I. TÊN VÀ TRỤ SỞ",
     "Điều 1. Tên doanh nghiệp và biểu trưng: Tên giao dịch quốc tế, địa chỉ trụ sở chính, số điện thoại liên hệ và bộ nhận diện thương hiệu logo của công ty được quy định tại Phụ lục I.",
     []),
    ("MD-41", "Dieu_le_cong_ty_2019", "CHƯƠNG V. NĂM TÀI CHÍNH",
     "Điều 30. Kỳ kế toán năm: Năm tài chính của công ty bắt đầu từ ngày 01 tháng 01 và kết thúc vào ngày 31 tháng 12 dương lịch hằng năm.",
     []),
    ("MD-42", "Chinh_sach_ban_hang_2021", "CHƯƠNG I. GIỜ MỞ CỬA SHOWROOM",
     "Điều 2. Thời gian phục vụ tại cửa hàng: Hệ thống showroom mở cửa đón khách từ 8 giờ 30 đến 21 giờ 00 tất cả các ngày trong tuần, kể cả thứ Bảy và Chủ nhật.",
     []),
    ("MD-43", "Quy_che_Marketing_2021", "CHƯƠNG I. QUẢN LÝ FANPAGE",
     "Điều 3. Lịch đăng bài truyền thông: Phòng Truyền thông lập kế hoạch nội dung mạng xã hội vào sáng thứ Hai hằng tuần, bảo đảm đúng bộ nhận diện màu sắc và phông chữ thương hiệu.",
     []),
    ("MD-44", "Noi_quy_ky_thuat_2020", "CHƯƠNG I. QUY TRÌNH REVIEW CODE",
     "Điều 4. Quy tắc đặt tên nhánh Git: Mọi yêu cầu hợp nhất mã nguồn phải vượt qua kiểm tra định dạng mã tự động và có ít nhất một kỹ sư cùng nhóm duyệt trước khi đóng thẻ công việc.",
     []),
    ("MD-45", "Noi_quy_nha_xuong_2020", "CHƯƠNG I. BÃI ĐỖ XE NỘI BỘ",
     "Điều 2. Điều phối xe tải ra vào cổng: Xe giao nhận hàng hóa vào khuôn viên nhà máy phải chạy dưới tốc độ 10 km/giờ, bật đèn cảnh báo và đỗ đúng vạch sơn quy định.",
     []),
    ("MD-46", "Noi_quy_nha_xuong_2020", "CHƯƠNG II. BẢO TRÌ MÁY LẠNH",
     "Điều 6. Vệ sinh điều hòa văn phòng: Bộ phận hành chính thuê đơn vị vệ sinh lưới lọc điều hòa trung tâm và kiểm tra đèn chiếu sáng hành lang vào tháng 4 và tháng 10 hằng năm.",
     []),
    ("MD-47", "Quy_che_mua_sam_2021", "CHƯƠNG I. ĐẶT VĂN PHÒNG PHẨM",
     "Điều 3. Dự trù giấy in và bút viết: Các phòng ban gửi phiếu đăng ký văn phòng phẩm định kỳ vào ngày 25 hằng tháng để Phòng Hành chính tổng hợp cấp phát vào đầu tháng sau.",
     []),
    ("MD-48", "So_tay_nhan_su_2020", "Mục 8. Tổ chức du lịch công ty",
     "Hoạt động nghỉ mát hè và tiệc tất niên cuối năm được tổ chức thường niên nhằm gắn kết đội ngũ; nhân viên đăng ký tham gia cùng người thân theo thông báo của Ban tổ chức.",
     []),
]


def main() -> None:
    catalog_rows = [
        json.loads(line)
        for line in CATALOG_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_id = {row["id"]: row for row in catalog_rows}

    changes = []
    for idx, cid in enumerate(SELECTED_IDS, 1):
        row = dict(by_id[cid])
        row["group_id"] = f"EVAL-G{idx:02d}-{row.get('domain', 'labor').upper()}"
        row["split"] = "test"
        changes.append(row)

    documents = []
    qrels: dict[str, list[str]] = {cid: [] for cid in SELECTED_IDS}
    for pid, title, section, text, rel_ids in PASSAGES:
        documents.append({
            "id": pid,
            "document_id": title,
            "title": title,
            "section": section,
            "text": text,
            "synthetic": True,
        })
        for cid in rel_ids:
            qrels[cid].append(pid)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "changes.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes),
        encoding="utf-8",
    )
    (OUT_DIR / "documents.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in documents),
        encoding="utf-8",
    )
    (OUT_DIR / "qrels.json").write_text(
        json.dumps(qrels, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Created {OUT_DIR}: {len(changes)} changes (8 domains), {len(documents)} passages, {sum(len(v) for v in qrels.values())} positive qrels.")


if __name__ == "__main__":
    main()
