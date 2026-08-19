# Báo Cáo Phân Tích Phương Án Lưu File - Hệ Thống Tuyển Dụng

## Phần A. Phân tích Input/Output

**1. Input (Dữ liệu đầu vào)**
- **Form Data (Dữ liệu bằng chữ):**
  - `ho_ten`: Chuỗi (Họ và tên ứng viên).
  - `email`: Chuỗi (Email, cần kiểm tra định dạng hợp lệ).
  - `so_dien_thoai`: Chuỗi (Số điện thoại liên hệ).
  - `vi_tri_ung_tuyen`: Chuỗi (Vị trí ứng tuyển).
- **Files (Dữ liệu tệp tin đính kèm):**
  - `cv`: File CV. Chỉ chấp nhận phần mở rộng `.pdf`, `.docx`. Tối đa 10MB.
  - `anh_dai_dien`: File Ảnh. Chỉ chấp nhận phần mở rộng `.jpg`, `.png`. Tối đa 3MB.

**2. Output (Kết quả đầu ra)**
- **Kết quả thành công:** Trả về thông báo "Nộp hồ sơ thành công", mã HTTP 200. Các file được lưu với tên mới (đảm bảo không trùng lặp) trong thư mục lưu trữ của hệ thống.
- **Kết quả thất bại:** Trả về thông báo lỗi cụ thể, mã HTTP 400 (Lỗi dữ liệu đầu vào) hoặc 500 (Lỗi máy chủ). Hệ thống dọn dẹp các file đang lưu dang dở, không tạo ra file rác.

**3. Các quy tắc và bẫy dữ liệu cần xử lý:**
- **Bẫy 1 (Nhiều người tải cùng lúc):** Không được dùng lệnh đọc toàn bộ file vào RAM một lúc để tránh bị cạn kiệt bộ nhớ (sập server).
- **Bẫy 2 (File vượt kích thước):** Phải kiểm tra dung lượng trong lúc đang đọc file (hoặc cộng dồn khi đọc từng khối), nếu vượt quá giới hạn thì phải cắt ngang quá trình, tránh ngốn RAM vô ích.
- **Bẫy 3 (Upload hai file nhưng file thứ hai lỗi):** Nếu hệ thống lưu CV thành công nhưng đến bước lưu ảnh lại bị lỗi (do quá dung lượng, sai định dạng...), hệ thống phải quay lui (Rollback), tức là xóa ngay file CV vừa lưu để không ghi nhận một hồ sơ chắp vá.
- **Bẫy 4 (File trùng tên):** Đổi tên file gốc thành một chuỗi ngẫu nhiên (dùng thư viện `uuid`) kết hợp với đuôi file gốc. Nhờ vậy, `CV.pdf` của người này sẽ không ghi đè lên `CV.pdf` của người khác.
- **Bẫy 5 (File malware đổi đuôi):** Hacker có thể đổi tên `virus.exe` thành `resume.pdf`. Nếu chỉ kiểm tra đuôi file, hệ thống sẽ bị lừa. Cần phải kiểm tra nội dung bên trong thông qua các byte nhận diện ở đầu file (gọi là Magic Number).

---

## Phần B. Đề xuất các giải pháp

**Giải pháp 1: Đọc toàn bộ file vào bộ nhớ (`await file.read()`)**
- *Cách làm:* Gọi lệnh đọc tất cả nội dung file vào biến trên RAM, sau đó ghi cục bộ biến đó vào ổ cứng một lần.
- *Ưu điểm:* Mã nguồn (code) cực kỳ ngắn gọn, đơn giản.
- *Nhược điểm:* Nếu có 100 người cùng upload file 10MB, server sẽ lập tức bị chiếm mất 1GB RAM. Rất dễ bị treo máy chủ nếu bị tấn công (Bẫy 1).

**Giải pháp 2: Đọc và ghi file theo từng khối (Chunking)**
- *Cách làm:* Dùng vòng lặp, mỗi lần chỉ đọc 1 đoạn nhỏ (chunk, ví dụ 1MB) rồi ghi ngay xuống ổ cứng, làm liên tục tới khi hết file.
- *Ưu điểm:* Dù file nặng 10MB hay 1GB, tại một thời điểm hệ thống chỉ tốn 1MB RAM cho mỗi file đang upload. Tiết kiệm bộ nhớ vượt trội, an toàn (Giải quyết Bẫy 1, Bẫy 2).
- *Nhược điểm:* Code dài và nhiều bước hơn.

**Giải pháp 3: Đọc/Ghi theo khối vào File Tạm, kiểm tra an toàn mới đưa vào hệ thống**
- *Cách làm:* Kết hợp Giải pháp 2, nhưng ban đầu file sẽ được ghi vào một thư mục tạm (`temp/`). Sau khi file đã được ghi xong hoàn toàn, nếu kiểm tra các tiêu chuẩn đều thỏa mãn thì hệ thống mới di chuyển (move) file vào thư mục chính. Nếu có bất cứ lỗi gì, hệ thống chỉ việc xóa sạch thư mục tạm của phiên làm việc đó.
- *Ưu điểm:* Giải quyết triệt để vấn đề "Rollback" (Bẫy 3). Cấu trúc an toàn, tránh để lại file rác trong thư mục hệ thống.
- *Nhược điểm:* Tốn thêm thao tác di chuyển file trên hệ điều hành, code phức tạp hơn.

---

## Phần C. So sánh và lựa chọn

| Tiêu chí | Giải pháp 1 (Đọc toàn bộ file) | Giải pháp 2 (Ghi theo chunk) | Giải pháp 3 (Lưu file tạm & Chunk) |
| :--- | :--- | :--- | :--- |
| **Dễ triển khai** | Rất Dễ (Viết 1 dòng code) | Trung Bình | Khó hơn một chút |
| **Mức sử dụng RAM** | Quá Cao (Nguy hiểm) | Thấp (An toàn) | Thấp (An toàn) |
| **Phù hợp file lớn** | Không (Gây tràn RAM) | Có | Có |
| **Kiểm tra kích thước**| Khó chặn sớm (Đã đọc hết rồi) | Chặn tốt (Cộng dồn khi đọc) | Chặn tốt |
| **Xử lý nhiều request**| Kém (Dễ sập hệ thống) | Tốt | Tốt |
| **Khả năng rollback** | Trung Bình | Trung Bình | **Rất Tốt** |
| **Nguy cơ file rác** | Cao (Nếu treo máy giữa chừng) | Có thể (Nếu xử lý try-catch kém) | **Thấp nhất** |
| **Độ dễ bảo trì** | Kém | Trung Bình | Cao (Logic chặt chẽ) |
| **Hiệu năng** | Nhanh nhưng rủi ro | Ổn định | Ổn định |

**Lựa chọn phù hợp nhất:** **Giải pháp 3 (Ghi file theo chunk vào thư mục tạm)**.
- **Giải thích lựa chọn:** Đối với một hệ thống quan trọng như thu thập hồ sơ người dùng (khoảng 5000/tháng), sự ổn định và dữ liệu toàn vẹn được ưu tiên hàng đầu. Việc lưu file tạm giúp chúng ta dễ dàng giải quyết bài toán "Lưu được CV nhưng lỗi ảnh", chúng ta chỉ việc dọn sạch file tạm mà không làm ảnh hưởng đến thư mục dữ liệu thật. Đồng thời, ghi file theo khối giúp chống ngốn RAM khi có nhiều người upload cùng lúc.
- **Điểm đánh đổi:** Lập trình viên phải viết nhiều code hơn, xử lý `try-except` cẩn thận hơn, và tốn thêm chi phí I/O (chuyển đổi vị trí file từ thư mục tạm sang thư mục thật).
- **Giải thích vì sao kiểm tra phần mở rộng chưa đủ:** Phần mở rộng (`.pdf`, `.jpg`) đơn giản chỉ là tên hiển thị, người dùng hoàn toàn có thể click chuột phải và đổi đuôi một file mã độc (malware.exe) thành (resume.pdf). Nếu server chỉ nhìn vào cái tên để xác nhận thì virus sẽ xâm nhập vào kho lưu trữ. Để an toàn, phải kiểm tra các byte đầu tiên của nội dung file (Magic Number/File Signature) để biết bản chất thực sự của file là gì.

---

## Phần D. Thiết kế và triển khai

Bạn có thể xem mã nguồn chi tiết tại file `main.py` và các kịch bản test tại `test_main.py`.

### Logic triển khai cơ bản (Lưu đồ thuật toán):
1. Nhận luồng dữ liệu (Form data + 2 File).
2. Kiểm tra định dạng email bằng Regular Expression. Truy vấn cơ sở dữ liệu xem ứng viên này (cùng email) đã nộp vị trí này chưa.
3. Sinh ID ngẫu nhiên (UUID) tạo tên mới cho CV và Ảnh, gán vào đường dẫn thuộc thư mục `temp/`.
4. Gọi hàm xử lý file CV:
   - Đọc 1MB đầu tiên: Kiểm tra ngay các byte đầu (Magic Bytes) xem có phải chuẩn định dạng PDF/DOCX không. Nếu không -> Báo lỗi.
   - Viết vòng lặp đọc tiếp 1MB mỗi lần. Vừa đọc vừa đếm.
   - Nếu tổng số Byte > 10MB -> Dừng, xóa file tạm, Báo lỗi.
5. Thực hiện tương tự hàm xử lý file Ảnh (tối đa 3MB, check Magic Bytes JPG/PNG).
6. **ROLLBACK:** Nếu bước 4 hoặc 5 xảy ra ngoại lệ (Lỗi), chạy vòng lặp xóa sạch mọi file tạm đã ghi.
7. Nếu mọi thứ suôn sẻ, Di chuyển (Move) CV và Ảnh từ `temp/` sang `uploads/`.
8. Trả về thông báo thành công cho ứng viên.
