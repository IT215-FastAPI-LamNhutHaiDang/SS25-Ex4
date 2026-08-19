import os
import shutil
import uuid
import re
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from typing import List

app = FastAPI(title="Hệ thống quản lý hồ sơ tuyển dụng", description="Mã nguồn tham khảo cho Ex4 - SS25")

# Khai báo các thư mục lưu trữ
UPLOAD_DIR = "uploads"
TEMP_DIR = "temp"

# Tự động tạo thư mục nếu chưa tồn tại trên máy chủ
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# Bảng Magic Bytes (File Signature) để nhận diện file thực chất
# Xem thêm: https://en.wikipedia.org/wiki/List_of_file_signatures
MAGIC_NUMBERS = {
    "pdf": b"%PDF",
    "jpg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
    "docx": b"PK\x03\x04" # DOCX bản chất là 1 file nén ZIP chứa nhiều file XML
}

# Công thức Regex kiểm tra email hợp lệ
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

def validate_email(email: str):
    """Kiểm tra tính hợp lệ của email."""
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=400, detail="Email không hợp lệ.")

def get_extension(filename: str):
    """Lấy phần mở rộng của file."""
    if not filename or "." not in filename:
        return ""
    return filename.split(".")[-1].lower()

async def save_file_with_chunking_and_validation(
    upload_file: UploadFile, 
    max_size_mb: int, 
    allowed_exts: List[str], 
    temp_filepath: str
):
    """
    Hàm lõi: Đọc file theo từng phần nhỏ (chunk), kiểm tra kích thước an toàn, 
    và xác thực nội dung file (Magic bytes). 
    """
    # 1. Kiểm tra phần mở rộng (đuôi file)
    ext = get_extension(upload_file.filename)
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400, 
            detail=f"File '{upload_file.filename}' không hợp lệ. Chỉ chấp nhận: {allowed_exts}"
        )

    max_bytes = max_size_mb * 1024 * 1024
    total_size = 0
    chunk_size = 1024 * 1024  # Cứ 1MB thì đọc/ghi 1 lần

    try:
        # Mở file tại thư mục tạm (temp) để ghi từ từ
        with open(temp_filepath, "wb") as f:
            
            # Đọc khối (chunk) đầu tiên
            first_chunk = await upload_file.read(chunk_size)
            if not first_chunk:
                raise HTTPException(status_code=400, detail="File rỗng không có nội dung.")
            
            # Bẫy 5: Kiểm tra nội dung (Magic bytes)
            magic_expected = MAGIC_NUMBERS.get(ext)
            if magic_expected and not first_chunk.startswith(magic_expected):
                raise HTTPException(
                    status_code=400, 
                    detail="Cảnh báo an ninh: Nội dung file bị làm giả (Malware đổi đuôi)."
                )

            # Ghi khối đầu tiên xuống đĩa cứng
            f.write(first_chunk)
            total_size += len(first_chunk)

            # Đọc các khối còn lại bằng vòng lặp while (Bẫy 1: Không đọc hết toàn bộ file vào RAM)
            while True:
                chunk = await upload_file.read(chunk_size)
                if not chunk: # Hết nội dung
                    break
                
                total_size += len(chunk)
                
                # Bẫy 2: Kiểm tra nếu dung lượng vượt mốc an toàn thì ngắt ngay
                if total_size > max_bytes:
                    raise HTTPException(
                        status_code=400, 
                        detail=f"File vượt quá kích thước cho phép ({max_size_mb} MB)."
                    )
                
                # Ghi khối tiếp theo
                f.write(chunk)
                
    except Exception as e:
        # Nếu có bất kỳ lỗi nào lúc đọc/ghi, ngay lập tức xóa file tạm để không tạo rác
        if os.path.exists(temp_filepath):
            os.remove(temp_filepath)
        raise e

def rollback_files(filepaths: List[str]):
    """Xóa dọn dẹp các file tạm nếu toàn bộ quy trình không thành công (Bẫy 3)."""
    for path in filepaths:
        if os.path.exists(path):
            os.remove(path)


# Dùng 1 list làm Database giả lập để lưu hồ sơ trên RAM
db_applications = []

@app.post("/ung-tuyen/")
async def submit_application(
    ho_ten: str = Form(...),
    email: str = Form(...),
    so_dien_thoai: str = Form(...),
    vi_tri_ung_tuyen: str = Form(...),
    cv: UploadFile = File(...),
    anh_dai_dien: UploadFile = File(...)
):
    # Kiểm tra tính hợp lệ của email
    validate_email(email)

    # Bẫy dữ liệu: Mỗi ứng viên chỉ gửi 1 hồ sơ cho cùng 1 vị trí
    for app_record in db_applications:
        if app_record["email"] == email and app_record["vi_tri_ung_tuyen"] == vi_tri_ung_tuyen:
            raise HTTPException(status_code=400, detail="Bạn đã nộp hồ sơ cho vị trí này rồi.")

    # Bẫy 4: Tạo tên ngẫu nhiên (UUID) để tránh file tải lên sau ghi đè lên file tải lên trước
    unique_id = str(uuid.uuid4())
    cv_ext = get_extension(cv.filename)
    anh_ext = get_extension(anh_dai_dien.filename)
    
    # Định nghĩa đường dẫn lúc tải (nằm ở temp)
    temp_cv_path = os.path.join(TEMP_DIR, f"{unique_id}_cv.{cv_ext}")
    temp_anh_path = os.path.join(TEMP_DIR, f"{unique_id}_anh.{anh_ext}")
    
    # Định nghĩa đường dẫn đích đến khi thành công (nằm ở uploads)
    final_cv_path = os.path.join(UPLOAD_DIR, f"{unique_id}_cv.{cv_ext}")
    final_anh_path = os.path.join(UPLOAD_DIR, f"{unique_id}_anh.{anh_ext}")

    try:
        # Bước 1: Lưu File CV
        await save_file_with_chunking_and_validation(
            upload_file=cv,
            max_size_mb=10, # Giới hạn 10MB
            allowed_exts=["pdf", "docx"],
            temp_filepath=temp_cv_path
        )

        # Bước 2: Lưu File Ảnh
        await save_file_with_chunking_and_validation(
            upload_file=anh_dai_dien,
            max_size_mb=3, # Giới hạn 3MB
            allowed_exts=["jpg", "png"],
            temp_filepath=temp_anh_path
        )

    except HTTPException as e:
        # Bẫy 3: Nếu một trong 2 file trên xảy ra lỗi, hàm Rollback sẽ xóa file đang lưu dang dở
        rollback_files([temp_cv_path, temp_anh_path])
        raise e 
        
    except Exception as e:
        # Xử lý các lỗi ngoại lệ (server đứt kết nối v.v.)
        rollback_files([temp_cv_path, temp_anh_path])
        raise HTTPException(status_code=500, detail="Lỗi máy chủ nội bộ trong quá trình lưu file.")

    # Bước 3: Nếu cả CV và Ảnh đều lưu tạm thành công -> Di chuyển sang kho chính
    shutil.move(temp_cv_path, final_cv_path)
    shutil.move(temp_anh_path, final_anh_path)

    # Ghi nhận vào cơ sở dữ liệu
    db_applications.append({
        "ho_ten": ho_ten,
        "email": email,
        "so_dien_thoai": so_dien_thoai,
        "vi_tri_ung_tuyen": vi_tri_ung_tuyen,
        "cv_file": final_cv_path,
        "anh_file": final_anh_path
    })

    return {
        "message": "Nộp hồ sơ thành công!", 
        "application_id": unique_id
    }
