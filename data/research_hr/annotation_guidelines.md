# Hướng dẫn gán nhãn — tập nhân sự pilot

## Quyết định cần đưa ra
Với mỗi cặp thay đổi pháp luật và đoạn quy trình, chọn:

- \`1\`: đoạn cần người phụ trách xem xét vì nội dung vận hành có thể bị thay đổi tác động.
- \`0\`: đoạn không thuộc phạm vi thay đổi cụ thể.
- \`uncertain\`: chưa đủ căn cứ; chuyển phân xử.

Nhãn 1 **không có nghĩa là vi phạm**. Đoạn đã cập nhật đúng vẫn có thể là 1 vì cần xác nhận.

## Cách đọc
Xác định chủ thể, hành động, đối tượng, điều kiện và ngoại lệ trong bản ghi thay đổi. Đánh dấu liên quan khi đoạn quy định một bước quy trình, thời hạn, biểu mẫu, ngưỡng, hồ sơ hoặc quyết định có thể bị thay đổi đó tác động. Không gán nhãn chỉ vì trùng từ khóa hay cùng chủ đề chung.

Các ví dụ thường không liên quan: phép năm với nghỉ lễ Quốc khánh; phụ cấp ca đêm với giới hạn giờ làm thêm theo tháng; khóa tài khoản với thanh toán khi chấm dứt hợp đồng. Khi nghi ngờ hai quy định có quan hệ, ghi uncertain và nêu câu hỏi cần phân xử.

## Quy trình
1. Hai người gán nhãn độc lập trên đủ 320 cặp, trước khi xem kết quả truy hồi.
2. Ghi nhãn, lý do cụ thể, mã người gán và ngày.
3. Không sửa nhãn gốc sau khi so sánh; thêm kết quả phân xử ở trạng thái riêng.
4. Người thứ ba hoặc giảng viên phân xử mọi bất đồng và ghi lý do.
5. Chỉ tạo qrels từ nhãn đã phân xử. Nhãn rỗng chỉ dùng khi đã rà toàn bộ kho và xác nhận không có đoạn liên quan.
6. Vì 8 thay đổi thuộc cùng một cặp bộ luật, giữ tất cả trong cùng split. Bộ này hiện chỉ là pilot, không có test độc lập.

## Tình trạng
Bảng \`annotation_pairs.csv\` có nhãn để trống. Tài liệu \`documents.jsonl\` được làm mù khỏi nhãn nháp. Không dùng bất kỳ gợi ý nhãn nào do trợ lý tạo làm ground truth.
