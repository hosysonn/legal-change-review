## BGE-M3 đã được nối vào web — 06/12/2026

Vào **Rà soát chính sách → Phương pháp tìm kiếm → BM25 + BGE-M3**,
chọn phạm vi và bấm **Tìm đoạn liên quan** hoặc **Rà soát tất cả thay đổi**.
Mặc định vẫn là BM25 để mở ứng dụng nhẹ; chọn phương pháp chưa nạp mô hình.

- Encoder có sẵn: BAAI/bge-m3, revision 5617a9f61b028005a4858fdac845db406aefb181.
  Web hợp nhất top-50 ứng viên BM25 có điểm dương và top-50 ngữ nghĩa bằng RRF (k=60).
  Đây là dense embedding 1.024 chiều của BGE-M3; không dùng sparse/multi-vector của model hoặc reranker.
- Mỗi lượt chạy một tiến trình CPU riêng, batch 2, 2 luồng, tối đa 256 token cho mỗi đoạn/truy vấn.
  Backend không import torch; worker thoát sau khi hoàn tất, lỗi, bị hủy, vượt 15 phút hoặc server bị đóng.
- Có tiến độ theo giai đoạn, nút **Dừng BGE-M3**, nối lại lượt đang chạy khi tải lại trang.
  Chỉ chạy một worker BGE-M3 tại một thời điểm; không lưu báo cáo dở.
- Cache vector theo nội dung/ID đoạn, revision, giới hạn token và phiên bản thư viện.
  Thay tài liệu hoặc cấu hình sẽ dùng khóa cache mới. Cache không giữ mô hình trong RAM.
- Báo cáo SQLite/CSV/HTML giữ phương pháp, RRF, BM25, cosine, revision, cấu hình thực chạy
  và SHA-256 của bản dữ liệu. Điểm không phải xác suất liên quan.
  Gợi ý ngữ nghĩa bổ sung vào nhóm cần xem xét; giữ nhãn người dùng đã sửa.
- Snapshot và cache có thể chứa/biểu diễn tài liệu công ty:
  data/neural_jobs và data/neural_cache được loại khỏi git và gói bàn giao.
  Chế độ web sử dụng trọng số đã cache và chạy offline, không tự gửi tài liệu cho dịch vụ ngoài.

**Đã xác minh:** 61 kiểm thử đơn vị/API qua; kiểm thử Edge cho tiến độ, hủy, tải lại,
cách ly kho và hiển thị 1440/390/320 px qua, không lỗi JavaScript.
Mô hình thật chạy trên CSDL tạm với 167 đoạn công khai và 15 truy vấn, trả 75 kết quả và lưu báo cáo.
Lượt dùng vector đã cache mất 30,070 giây; peak working set của worker 1.940,6 MB.
Lượt mã hóa mới trước đó cần khoảng vài phút; thời gian và RAM thay đổi theo máy/nội dung.
Đã kiểm tra tiến trình thực sự thoát và backend không import torch.
Đây là kiểm thử vận hành, chưa phải chứng minh độ chính xác cao hơn BM25 hay fine-tuning.

Biên bản: artifacts/semantic/real-check.json; báo cáo mẫu công khai:
artifacts/semantic/bao-cao-bge-m3-public.html và ket-qua-bge-m3-public.csv.
Cấu hình: data/neural_config.json. Môi trường .venv-neural và trọng số không được đóng gói ZIP;
máy khác cần cài requirements-neural.txt trong môi trường riêng và tải đúng revision trước khi chạy.
CLI nghiên cứu giữ cách xếp hạng cũ để tái lập kết quả; luồng RRF trên web được mô tả riêng ở trên.

## Hướng dẫn sử dụng trong app

Mở http://127.0.0.1:8000/#guide hoặc chọn **Hướng dẫn sử dụng** ngay dưới **Báo cáo đã lưu**.
Có 6 bước mở/thu gọn, các nút tới đúng thao tác, giải thích ba nhóm kết quả và tìm câu hỏi thường gặp.
Màn hình Tổng quan có lối vào cho người mới; Ctrl+K cũng tìm được tab này.
Thanh điều hướng điện thoại có 5 mục. Trạng thái kho và nút bắt đầu trong hướng dẫn theo kho đang chọn.

## Danh mục đối chiếu hiện tại: 15 chủ đề — kiểm tra nguồn 06/12/2026

- Kho công ty, kho PVN và kho mô phỏng trên app sử dụng danh mục phiên bản 2026.12.06.
- Bổ sung: lương tối thiểu vùng 2026, hợp đồng điện tử và chuyển tiếp 2026, phạm vi BHXH bắt buộc,
  thai sản khi sinh con thứ hai, học nghề/tập nghề, dữ liệu cá nhân trong nhân sự, tuổi nghỉ hưu năm 2026.
- Tám chủ đề cũ được đối chiếu lại với Bộ luật Lao động hợp nhất 18/VBHN-VPQH ngày 12/02/2026.
  Đã sửa diễn giải sai về miễn báo trước tại Điều 36: thông tin không trung thực tại điểm g vẫn phải báo trước.
- Có nguồn, ngày kiểm tra, căn cứ và mốc áp dụng cho từng mục. Nội dung là tóm tắt có nguồn, chưa qua chuyên gia độc lập.
- Văn bản mới đã ban hành nhưng áp dụng năm 2027 được tách riêng: Nghị định 399/2026 về lương tối thiểu,
  Luật 52/2026/QH16 và các mốc chuyển tiếp/lộ trình. Không dùng sớm trong phần quy định đang áp dụng.
- Đây là bản dữ liệu cập nhật thủ công, không tự theo dõi mọi văn bản pháp luật. Phải cập nhật trước 01/01/2027.
  App chặn lượt rà soát mới khi bản danh mục đã tới mốc cần cập nhật; báo cáo đã lưu vẫn mở được.
- Tài liệu, nhãn còn phù hợp và báo cáo cũ được giữ. Có sao lưu trước khi nâng cấp.
- Bộ dữ liệu nghiên cứu gốc data/expanded_pilot_hr (có qrels) giữ nguyên; app dùng bản sao ở
  data/app_workspaces/expanded_pilot_hr để các kết quả nghiên cứu cũ vẫn tái lập được.
- Kiểm tra hiện tại: xem mục BGE-M3 ở đầu tài liệu; các bộ nghiên cứu phía dưới giữ nguyên.

Dữ liệu quản lý: data/legal_catalog/current.jsonl và catalog.json. Bản gốc nguồn và SHA-256:
data/legal_catalog/sources_manifest.json. Tài liệu xem/in:
docs/Danh_muc_phap_luat_15_chu_de_06-12-2026.html.
Các phần thí điểm lịch sử ở dưới mô tả các bộ nghiên cứu giữ nguyên, không thay thế danh mục app hiện tại.

## Luồng doanh nghiệp — cập nhật 06/12/2026

Tạo/chọn kho công ty → tải nhiều PDF/DOCX/TXT → bấm **Tải lên và phân tích bộ tài liệu**
→ chọn toàn bộ hoặc một nhóm thay đổi pháp luật → rà soát → mở ba nhóm kết quả → xuất CSV/HTML.

- Thanh quy trình bốn bước chỉ rõ kho đang dùng và thao tác tiếp theo.
- Tải tệp và trích xuất văn bản được nối thành một thao tác; trạng thái, số đoạn và lỗi hiện riêng cho từng tệp.
- Tệp đang chờ xử lý phải được phân tích trước khi tạo lượt rà soát mới; tệp đọc lỗi được nêu rõ.
- Trạng thái trích xuất được lưu trong ingestion_manifest.json của từng kho. Kiểm tra phiên bản tệp dùng kích thước
  và thời điểm sửa; không phải chữ ký kiểm chứng tính nguyên bản của tài liệu.
- Backend nhận change_ids để rà soát nhóm đã chọn và từ chối danh sách rỗng, trùng hoặc ngoài danh mục.
- Báo cáo lưu ảnh chụp trạng thái bộ tài liệu tại thời điểm chạy, gồm tệp lỗi chưa được đưa vào kết quả.
- Số đếm ba nhóm là cặp thay đổi–đoạn trong các kết quả top-k được trả về; không phải toàn bộ đoạn của doanh nghiệp.
  Không tìm thấy tín hiệu từ khóa không có nghĩa là đã tuân thủ.
- Web app mặc định BM25; có thể chọn BM25 + BGE-M3. Mở trang không tự nạp mô hình; chưa fine-tuning.

Xác minh luồng doanh nghiệp; kiểm thử trình duyệt với kho và SQLite tạm qua:
nhiều tệp, lỗi từng tệp, chọn phạm vi, ba nhóm thu gọn, bằng chứng, xuất báo cáo,
lưu trạng thái sau tải lại trang, sáng/tối, không tràn ngang ở 1440 px và 390 px, không lỗi JavaScript.
Biên bản máy đọc được: artifacts/enterprise-workflow/checks.json.

## Bản ứng dụng cục bộ

- Bấm đúp `start-app.cmd` hoặc chạy `python -X utf8 -m src.webapp`, mở http://127.0.0.1:8000.
- Kết quả được tóm tắt trong ba thẻ: Liên quan, Chưa chắc, Ít tín hiệu liên quan; chỉ mở nội dung khi chọn thẻ, phân trang tối đa 5 kết quả, giữ đúng chỉ mục thay đổi khi sửa nhãn.
- Giao diện lấy cảm hứng từ ứng dụng desktop: nền kính mờ, chuyển trang nhẹ, dock điện thoại, sáng/tối, điều hướng Ctrl/Command+K; tôn trọng tùy chọn giảm chuyển động.
- Kho riêng theo công ty: tạo/chọn kho, tài liệu và nhãn tách biệt, lọc báo cáo theo kho, lưu trữ/khôi phục không xóa dữ liệu. PVN giữ ở kho minh họa.
- Năm màn hình: Tổng quan, Rà soát chính sách, Kho tài liệu, Báo cáo đã lưu, Hướng dẫn sử dụng; điều hướng bằng URL hash, giữ kết quả khi chuyển màn hình.
- Nhập DOCX/TXT/PDF văn bản → tách đoạn → tự tạo gợi ý nhãn cho hai kiểu truy vấn.
- Rà soát toàn bộ danh mục thay đổi bằng một nút; xem điều khoản cũ/mới và các từ khớp.
- Lưu lịch sử báo cáo trong SQLite; xuất CSV và HTML độc lập, mở HTML rồi In/Lưu PDF.
- Sửa nhãn có ghi chú; giữ nhãn đã sửa khi nhập lại nếu đoạn và truy vấn không đổi. Có bản sao lưu trước khi nhập lại.
- Không gắn nhãn của thay đổi có sẵn vào truy vấn người dùng nhập riêng. Không trình bày đoạn có điểm BM25 bằng 0 như kết quả khớp.
- `HUONG_DAN_SU_DUNG.txt`: hướng dẫn thao tác và phạm vi dữ liệu.
- `artifacts/delivery/`: báo cáo mẫu, ảnh giao diện và kết quả kiểm tra trình duyệt.

Bản này dùng BM25/bộ gợi ý từ khóa V2 và tùy chọn BM25 + BGE-M3; chưa huấn luyện neural trên nhãn chuyên gia. Corpus công khai hiện có 167 đoạn từ một dự thảo PVN 2020; danh mục app có 15 chủ đề với mốc kiểm tra 06/12/2026. Nhãn yếu chưa phải ground truth, chưa có bộ đánh giá độc lập cho corpus này.

# NLP rà soát tài liệu khi quy định thay đổi



Dự án học phần của Hồ Sỹ Sơn. Đầu vào là một cặp điều khoản cũ/mới và truy vấn mô tả thay đổi; đầu ra là danh sách đoạn tài liệu nội bộ cần rà soát, kèm bằng chứng nguyên văn và vị trí đoạn.



**Câu hỏi nghiên cứu:** biểu diễn nghĩa vụ đã thay đổi có truy hồi đúng đoạn cần rà soát tốt hơn truy vấn dùng nguyên văn điều khoản mới không?



## Chạy ngay trên Windows



CLI BM25 cơ bản dùng Python 3.11 trở lên. Web nhập PDF cần requirements-ingest.txt; kiểm thử cache vector cần numpy; BGE-M3 cần requirements-neural.txt trong môi trường riêng.

Mở terminal ở thư mục có README này:



~~~powershell

python -m src.cli --mode validate --data data/pilot_hr

python -m src.cli --mode compare --data data/pilot_hr --k 5

python -m src.cli --mode evaluate --data data/pilot_hr --k 5 --output artifacts/pilot_hr

Start-Process .\artifacts\pilot_hr\review.html

~~~



Kết quả xuất ra gồm:



- **review.html**: báo cáo mở trực tiếp bằng trình duyệt, xem cặp điều khoản, nguồn và các đoạn được xếp hạng.

- **results.json**: toàn bộ thứ hạng, chỉ số từng truy vấn, đoạn bị bỏ sót, cấu hình và SHA-256 dữ liệu/mã nguồn.

- **summary.csv**: bảng chỉ số tổng hợp, mã hóa UTF-8 BOM để mở trong Excel.



Nếu terminal đang ở thư mục PROJECT 1, chạy **cd legal-change-review** trước.

Trong VS Code có thể mở **legal-change-review.code-workspace** rồi dùng Terminal → Run Task.

F5 có cấu hình chạy ca thí điểm.



## Dữ liệu hiện có



| Thư mục | Nội dung | Dùng để |

| --- | --- | --- |

| data/ | 3 thay đổi và 10 đoạn hoàn toàn giả định, giữ nguyên bản bàn giao | Kiểm tra hồi quy |

| data/pilot_hr/ | 1 thay đổi pháp luật lịch sử về nghỉ Quốc khánh, 12 đoạn nội bộ mô phỏng, 4 đoạn liên quan | Thử quy trình nguồn → nhãn → truy hồi → báo cáo |



Ca thí điểm đối chiếu Điều 115 Bộ luật 2012 và Điều 112 Bộ luật 2019. Nguồn cũ: [Cổng Chính phủ, 10/2012/QH13](https://chinhphu.vn/?docid=163542&pageid=27160). Thông tin văn bản mới và ngày hiệu lực: [Cổng Chính phủ, 45/2019/QH14](https://vanban.chinhphu.vn/?docid=198540&pageid=27160). Văn bản mới được đọc từ [bản hợp nhất chính thức 125/VBHN-VPQH, trang 43](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/125-vbhn-vpqh.pdf#page=43); đường dẫn bản ký gốc cũng được lưu trong bản ghi.



Đây là ca nghiên cứu thay đổi lịch sử có hiệu lực từ 01/01/2021, không phải hướng dẫn lịch nghỉ năm hiện tại. Nội dung trích ghép câu dẫn với điểm đ, đánh dấu […] ở phần lược bỏ. Điều 111, khoản 2–3 Điều 112 và Điều 220 được lưu làm ngữ cảnh cần xem xét. Việc đọc nguồn bằng trợ lý đã được ghi trạng thái; cần người duyệt lại bản gốc trước khi đóng băng tập nghiên cứu.



**Nhãn do trợ lý soạn, chưa có người gán nhãn độc lập.** Một đoạn đã phù hợp quy định mới vẫn có thể mang nhãn liên quan. annotations.jsonl giải thích cả 12 cặp dương/âm; dataset_card.json mô tả phạm vi, hạn chế. Một truy vấn không đủ để kết luận giả thuyết hay kiểm định thống kê.



## Thí nghiệm



Hai loại truy vấn dùng chung một kho đoạn:



- **verbatim**: trường new_text, nguyên văn phần điều khoản mới được chọn.

- **change**: trường change_query, bản mô tả thay đổi viết trước khi đánh giá.



Các phương pháp có thể chọn độc lập:



- **bm25**: chỉ mục BM25, chuẩn hóa Unicode NFC, tách âm tiết giữ dấu và số.

- **dense**: embedding BGE-M3 và cosine similarity.

- **hybrid**: BM25 + dense, hợp nhất bằng Reciprocal Rank Fusion với hằng số 60.

- **reranker**: hybrid rồi BGE-reranker-v2-m3 trên top --candidates, giữ đuôi thứ hạng còn lại.



Các phương pháp dùng nội dung text của đoạn; tiêu đề và mục dùng để hiển thị. BM25 giữ các đoạn có điểm 0 ở cuối và phá hòa theo ID; thứ hạng vẫn được trả về khi không có từ khớp, không phải chứng cứ rằng đoạn có liên quan.



~~~powershell

py -3.11 -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements-neural.txt

.\.venv\Scripts\python.exe -m src.cli --mode evaluate --data data/pilot_hr --neural --k 5 --output artifacts/neural

~~~



Lần đầu tải trọng số cần Internet và có thể tốn đáng kể thời gian/dung lượng. Mặc định chạy BM25; **trọng số neural chưa được tải/chạy kiểm chứng trong lần bàn giao này**. Đã kiểm tra logic giữ đuôi reranker bằng mô hình giả lập, điều đó không thay thế chạy mô hình thật.



Ví dụ chỉ chạy dense: **--methods dense**. **--neural** là cách viết tắt cho cả bốn phương pháp khi không có --methods.



Tham số quan trọng: --k, --candidates, --split pilot|train|dev|test|all, --device cpu|cuda, --batch-size, --max-length, --encoder-revision, --reranker-revision.

Giới hạn mặc định 512 token; văn bản dài có thể bị cắt. Cố định revision theo commit Hugging Face khi thực hiện thí nghiệm chính thức. Gói phụ thuộc hiện có giới hạn phiên bản, chưa là lockfile.



Tài liệu tích hợp: [BGE-M3](https://huggingface.co/BAAI/bge-m3), [BGE reranker v2 M3](https://huggingface.co/BAAI/bge-reranker-v2-m3).



## Chỉ số và khả năng chạy lại



Recall@k = số đoạn liên quan trong top-k / tổng số đoạn liên quan.

MRR@k = trung bình nghịch đảo vị trí đoạn liên quan đầu tiên trong top-k.

nDCG@k dùng nhãn nhị phân và giảm trọng số theo log2 vị trí.



Các truy vấn có qrels rỗng được đếm riêng và loại khỏi trung bình ba chỉ số (không gán điểm 1). Nếu tất cả truy vấn không có đoạn liên quan, chỉ số là null. Chưa có bộ phân loại “không có kết quả phù hợp”.



Thời gian truy vấn không gồm nạp mô hình/lập chỉ mục; setup_seconds ghi riêng. Mỗi phương pháp chạy riêng một lần cho mỗi truy vấn; hybrid bao gồm BM25+dense, reranker bao gồm cả hybrid. Đây chưa phải đo độ trễ ổn định sau warm-up.



~~~powershell

python -B -m unittest discover -s tests -v

python -m src.cli --mode evaluate

~~~



Bộ giả định ban đầu phải giữ Recall@3 = 1.000 ở cả hai loại truy vấn; MRR@3 lần lượt 0.833 và 1.000. Đây là kiểm tra kỹ thuật, không phải kết quả nghiên cứu.



## Quy ước nhập dữ liệu



**changes.jsonl**: mỗi dòng là object với id, old_text, new_text, change_query, synthetic (boolean).

Nếu synthetic=false, bổ sung source_url, old_source_url, old_locator, new_locator, effective_date (YYYY-MM-DD), group_id, verification_status. Xác thực URL chỉ kiểm tra cấu trúc, không chứng nhận nguồn có thẩm quyền.



**documents.jsonl**: id, document_id, title, section, text, synthetic.

**qrels.json**: ánh xạ ID thay đổi tới danh sách đoạn liên quan; cũng hỗ trợ object theo loại truy vấn, ví dụ {"verbatim": ["đoạn luật mới"], "change": ["đoạn luật cũ", "đoạn luật mới"]}. Qrels cũ dạng danh sách tiếp tục được dùng chung cho mọi loại truy vấn.

Chế độ compare/validate chạy được khi thiếu qrels; evaluate bắt buộc có nhãn.



Nếu dùng split, cần group_id; trình kiểm tra từ chối một nhóm nằm ở nhiều split. Bộ expanded_pilot_hr vẫn là dữ liệu pilot mô phỏng. Tập data/heldout_wage_test là lát kiểm tra nhỏ, tách theo nhóm văn bản lương tối thiểu 2022–2024, có trích đoạn gắn nguồn và qrels riêng theo loại truy vấn; đây chưa phải benchmark đại diện. Phạm vi hiện thực hiện sửa đổi có đủ cặp cũ/mới, chưa hỗ trợ điều khoản thêm mới/xóa toàn bộ với một vế rỗng.



## Liên hệ bài báo và lộ trình học phần



Barrientos và cộng sự (2026), [Taming the Complexity of Legal Change for Business Process Compliance](https://doi.org/10.1007/s12599-026-01008-x), mục 6.1–6.2, trang 1161–1164. LegalChanges4BPC phát hiện/cấu trúc thay đổi và đánh giá liên quan đến tuân thủ; bài nêu kết nối tới tài liệu và quy trình cụ thể là hướng mở rộng. Dự án này khảo sát truy hồi đoạn tiếng Việt từ thay đổi đã biết, chưa tái hiện đầy đủ pipeline LLM của bài.



Để hoàn thiện nghiên cứu học phần:



1. Chốt miền nghiệp vụ và thu thập thêm các nhóm sửa đổi độc lập, lưu nguồn và điều kiện áp dụng.

2. Viết tài liệu mô phỏng độc lập với truy vấn; thêm nhiễu khác chủ thể/đối tượng/thời hạn.

3. Nhờ ít nhất một người khác duyệt nhãn, giải quyết bất đồng và ghi lý do.

4. Chia dev/test theo nhóm sửa đổi trước khi chọn tham số; giữ test chưa nhìn.

5. Chạy đủ 4 phương pháp × 2 loại truy vấn; phân tích đoạn bỏ sót, kết quả sai và độ trễ.

6. Viết báo cáo gồm bài toán, liên hệ bài gốc, thiết kế dữ liệu, phương pháp, thực nghiệm và hạn chế. Chỉ kết luận từ kết quả đã chạy trên tập đánh giá đã chốt.



## Cấu trúc mã



- src/data.py: đọc và xác thực dữ liệu, kiểm tra tách nhóm.

- src/retrieval.py: BM25, dense, RRF, reranker.

- src/evaluation.py: các chỉ số truy hồi.

- src/cli.py: chạy thí nghiệm và xuất JSON/CSV/HTML.

- tests/test_pipeline.py: kiểm thử tính chỉ số, dữ liệu, Unicode, logic reranker và CLI.

- artifacts/: báo cáo chạy và bản sao các tệp trước khi nâng cấp; không đưa vào Git.



## Kết quả đã chạy ngày 01/12/2026



BM25, ca pilot_hr, k=5, một truy vấn, nhãn thí điểm do trợ lý soạn:



| Truy vấn | Recall@5 | MRR@5 | nDCG@5 |

| --- | --- | --- | --- |

| Nguyên văn phần điều khoản mới | 0.750 | 0.500 | 0.610 |

| Mô tả thay đổi | 0.750 | 0.500 | 0.610 |



Cả hai xếp HR05 (Tết Dương lịch) ở vị trí đầu do nhiều từ chung về nghỉ hưởng lương. HR02 (chấm công kỳ lễ tháng Chín) bị bỏ sót trong top-5, xếp thứ 10 với nguyên văn và thứ 8 với mô tả thay đổi. Đây là ví dụ sai khác giữa trùng từ và đúng ngữ cảnh nghiệp vụ; chưa đủ dữ liệu để quy kết nguyên nhân chung hoặc chọn mô hình thắng.



Không điều chỉnh truy vấn/nhãn sau khi thấy kết quả để làm đẹp chỉ số. Ca này thuộc pilot; khi thử cải tiến cần đánh giá lại trên các nhóm chưa dùng phát triển.





## Tập pilot nghiên cứu nhân sự

Dữ liệu làm việc nằm trong \`data/research_hr/\`:

- \`changes.jsonl\`: 8 thay đổi từ Bộ luật Lao động 2012 sang 2019; cùng một nhóm nguồn, đánh dấu \`pilot\`.
- \`documents.jsonl\`: 40 đoạn quy trình nhân sự mô phỏng, không chứa nhãn.
- \`annotation_pairs.csv\`: 320 cặp thay đổi–đoạn với trường nhãn để trống.
- \`annotation_guidelines.md\`: hướng dẫn gán nhãn độc lập và phân xử.
- \`dataset_card.json\`: phạm vi, nguồn và giới hạn.

Chạy truy hồi xem thứ hạng, chưa tính chỉ số đánh giá:

~~~powershell
python -m src.cli --mode compare --data data/research_hr --k 5
~~~

Không chạy \`--mode evaluate\` cho tập này trước khi hai người gán nhãn độc lập, phân xử bất đồng và tạo \`qrels.json\`. Các thay đổi đều thuộc cùng một cặp văn bản nên phải ở cùng split; tám ca này chưa phải tám mẫu độc lập.

## Nhập tài liệu nội bộ

Công cụ nhập chạy cục bộ, đọc DOCX/TXT bằng thư viện chuẩn và PDF văn bản bằng `pypdf`. Tài liệu scan cần OCR trước; luôn kiểm tra lại phần trích xuất.

~~~powershell
python -m pip install -r requirements-ingest.txt
python -m src.ingest --input .\private_hr_docs --output data\real_hr\documents.jsonl --changes data\real_hr\changes.jsonl
python -m src.cli --mode validate --data data\real_hr
# Sau khi g?n ?? nh?n 0/1 v? x? l? uncertain:
python -m src.annotations --data data\real_hr
python -m src.cli --mode validate --data data\real_hr
python -m src.cli --mode evaluate --data data\real_hr --k 5 --output artifacts\real_hr
~~~

Đặt tài liệu trong `private_hr_docs`; thư mục và `data/real_hr/` đã được gitignore. Công cụ tạo `documents.jsonl` và bảng `annotation_pairs.csv` trống khi có `--changes`; không tự gán nhãn hay gửi tài liệu lên mạng. Sau khi gán nhãn, dùng `python -m src.annotations --data data/real_hr` để tạo qrels; lệnh sẽ chặn cặp thiếu/trùng và nhãn trống/uncertain.


## Ứng dụng web MVP

Chạy `python -m src.webapp`, sau đó mở `http://127.0.0.1:8000`. Ứng dụng chạy local, mặc định dùng corpus công khai PVN 2020 (dự thảo); tải DOCX/TXT/PDF vào giao diện để nhập kho thật. Backend lưu dữ liệu trong SQLite tại `data/legal_review.sqlite3` (file local, được gitignore); JSONL vẫn giữ làm bản trao đổi/backup.


## Tập kiểm tra độc lập nhỏ

Chạy BM25 trên nhóm văn bản chưa xuất hiện trong pilot HR:

~~~powershell
python -X utf8 -m src.cli --mode validate --data data/heldout_wage_test --split test
python -X utf8 -m src.cli --mode evaluate --data data/heldout_wage_test --split test --k 2 --output artifacts/heldout_wage_test
~~~

Bốn truy vấn theo vùng đối chiếu mức lương tối thiểu trong Nghị định 38/2022/NĐ-CP và Nghị định 74/2024/NĐ-CP. Tám đoạn là bản chuyển thể có gắn nguồn từ dòng bảng; 64 cặp qrels phân biệt truy vấn nguyên văn (đoạn luật mới) với truy vấn mô tả thay đổi (cả hai phiên bản). Tập này nhỏ, qrels đang chờ rà soát độc lập và chỉ dùng đánh giá hồi quy ban đầu; không chứng minh khả năng khái quát hay phản ánh quy định hiện hành. Chi tiết nguồn nằm trong data/heldout_wage_test/legal_source_audit.md.

 
## AI-assisted weak labels and public HR corpus

The app uses the explicitly selected company workspace. PVN and the synthetic demo are separate built-in workspaces. Existing data/real_hr uploads are registered in place as a legacy company workspace. New companies use data/company_hr/company_<uuid> and company_hr_docs/company_<uuid>; new workspaces start empty and never fall back to PVN passages. The current public corpus contains 167 passages extracted from one publicly hosted 2020 PVN draft. The PDF is marked as a draft; it is not presented as adopted or currently applicable policy.

Run the transparent pre-labeler again with:

~~~powershell
python -X utf8 -m src.weak_label --data data/public_hr_corpus --output data/public_hr_corpus/annotation_pairs.csv
~~~

The current app CSV has 5,010 machine-generated rows for 15 catalog topics, two query types and 167 passages. The frozen eight-change research sets remain separate. It uses concept phrase rules plus BM25 candidate rank and records heuristic confidence bands (not calibrated probabilities), rationale, label source and review status. Labels are weak candidates, not expert annotations. No qrels are produced, so do not use them as held-out evaluation ground truth. V2 normalizes Vietnamese đ/d for phrase matching and checks word boundaries. The web app displays each suggestion and lets a reviewer correct it; that correction remains marked as pending adjudication.

A second public company HR management regulation was discovered, but the host did not resolve during download and it has not been added. The next data target should be the user's own approved HR policies; public samples can test the pipeline but cannot substitute for those policies.
