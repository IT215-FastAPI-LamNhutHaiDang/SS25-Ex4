import io
import os
import pytest
from fastapi.testclient import TestClient
from main import app, TEMP_DIR, UPLOAD_DIR

client = TestClient(app)

# Helper function để đếm số lượng file trong một thư mục
def count_files(directory):
    return len([name for name in os.listdir(directory) if os.path.isfile(os.path.join(directory, name))])

def test_case_1_thanh_cong():
    """
    Case 1: Upload thành công một hồ sơ hợp lệ.
    Kiểm tra cả trạng thái trả về và việc file được lưu vào đúng thư mục đích.
    """
    # Tạo nội dung giả có chứa Magic Bytes đúng định dạng
    pdf_content = b"%PDF-1.4 Noi dung PDF gia lap"
    jpg_content = b"\xff\xd8\xff Noi dung anh JPG gia lap"
    
    # Đếm số file đang có
    initial_uploads = count_files(UPLOAD_DIR)

    response = client.post(
        "/ung-tuyen/",
        data={
            "ho_ten": "Nguyen Van A",
            "email": "nguyenvana_case1@example.com",
            "so_dien_thoai": "0123456789",
            "vi_tri_ung_tuyen": "Backend Developer"
        },
        files={
            "cv": ("resume_a.pdf", io.BytesIO(pdf_content), "application/pdf"),
            "anh_dai_dien": ("avatar_a.jpg", io.BytesIO(jpg_content), "image/jpeg")
        }
    )
    
    assert response.status_code == 200
    assert response.json()["message"] == "Nộp hồ sơ thành công!"
    
    # Thư mục upload phải tăng thêm 2 file (1 CV, 1 ảnh)
    assert count_files(UPLOAD_DIR) == initial_uploads + 2


def test_case_2_file_anh_vuot_qua_dung_luong_kiem_tra_rollback():
    """
    Case 2 (Bẫy 2 & 3): Upload CV thành công, nhưng ảnh đại diện > 3MB.
    Hệ thống phải báo lỗi và CHẮC CHẮN RẰNG file CV đã được rollback (xóa khỏi thư mục tạm),
    không tạo thành rác trên server.
    """
    pdf_content = b"%PDF-1.4 Noi dung PDF hop le"
    
    # Tạo nội dung giả jpg lớn hơn 3MB (3 * 1024 * 1024 bytes = ~3.14MB)
    # Gắn Magic bytes ở đầu để vượt qua vòng kiểm tra định dạng
    large_jpg_content = b"\xff\xd8\xff" + (b"0" * int(3.5 * 1024 * 1024))

    initial_temps = count_files(TEMP_DIR)
    initial_uploads = count_files(UPLOAD_DIR)

    response = client.post(
        "/ung-tuyen/",
        data={
            "ho_ten": "Tran Thi B",
            "email": "tranthib_case2@example.com",
            "so_dien_thoai": "0987654321",
            "vi_tri_ung_tuyen": "Tester"
        },
        files={
            "cv": ("resume_b.pdf", io.BytesIO(pdf_content), "application/pdf"),
            "anh_dai_dien": ("avatar_b.jpg", io.BytesIO(large_jpg_content), "image/jpeg")
        }
    )
    
    assert response.status_code == 400
    assert "vượt quá kích thước cho phép" in response.json()["detail"]
    
    # Kịch bản Rollback: CV đã được lưu nhưng Ảnh gặp lỗi -> Phải xóa CV
    # Vậy nên số file trong temp và upload phải giữ nguyên
    assert count_files(TEMP_DIR) == initial_temps
    assert count_files(UPLOAD_DIR) == initial_uploads


def test_case_3_malware_doi_duoi():
    """
    Case 3 (Bẫy 5): Kẻ xấu tải lên file malware `virus.exe` nhưng đổi tên thành `resume.pdf`.
    Server phải đọc Magic Bytes và từ chối.
    """
    # Không có signature b"%PDF" ở đầu, thay vào đó là signature của Windows Executable
    malware_content = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00Day la malware thuc thi"

    jpg_content = b"\xff\xd8\xff Noi dung anh JPG gia lap"

    response = client.post(
        "/ung-tuyen/",
        data={
            "ho_ten": "Hacker",
            "email": "hacker@evil.com",
            "so_dien_thoai": "0111111111",
            "vi_tri_ung_tuyen": "System Admin"
        },
        files={
            "cv": ("resume.pdf", io.BytesIO(malware_content), "application/pdf"),
            "anh_dai_dien": ("avatar.jpg", io.BytesIO(jpg_content), "image/jpeg")
        }
    )
    
    assert response.status_code == 400
    assert "Nội dung file bị làm giả" in response.json()["detail"]


def test_case_4_chong_gui_trung_ho_so():
    """
    Case 4: Một ứng viên chỉ được gửi một hồ sơ cho cùng một vị trí.
    """
    pdf_content = b"%PDF-1.4 Noi dung PDF"
    jpg_content = b"\xff\xd8\xff Noi dung JPG"

    data_form = {
        "ho_ten": "Le Van C",
        "email": "levanc_case4@example.com",
        "so_dien_thoai": "0333333333",
        "vi_tri_ung_tuyen": "Project Manager"
    }

    # Lần nộp 1: Sẽ thành công
    res1 = client.post(
        "/ung-tuyen/",
        data=data_form,
        files={
            "cv": ("resume1.pdf", io.BytesIO(pdf_content), "application/pdf"),
            "anh_dai_dien": ("avt1.jpg", io.BytesIO(jpg_content), "image/jpeg")
        }
    )
    assert res1.status_code == 200

    # Lần nộp 2: Sẽ báo lỗi vì trùng email + vị trí
    res2 = client.post(
        "/ung-tuyen/",
        data=data_form,
        files={
            "cv": ("resume2.pdf", io.BytesIO(pdf_content), "application/pdf"),
            "anh_dai_dien": ("avt2.jpg", io.BytesIO(jpg_content), "image/jpeg")
        }
    )
    
    assert res2.status_code == 400
    assert "Bạn đã nộp hồ sơ cho vị trí này rồi" in res2.json()["detail"]
