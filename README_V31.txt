HAD AI Studio V3.1 - Character LoRA
Sao lưu thư mục Studio, dừng app và mobile, giải nén ZIP đè vào thư mục V3.0. Giữ START.bat, ComfyUI, models, outputs và profiles cũ. Chạy START.bat như trước.
Tải LoRA đúng Base Model (RealVisXL là SDXL), chép vào ComfyUI/models/loras, bấm Kết nối / tải model. Chọn LoRA, bật LoRA, nhập trigger words từ tác giả. Model strength mặc định 0.8; CLIP để trống dùng cùng strength. Có 3 slot; thử 1 slot trước, FaceID tắt. Kiểm tra Base Model dựa vào tên hoặc khai báo, không đọc trọng số/metadata, không đảm bảo tương thích tuyệt đối. Smart Negative bổ sung vào negative hiện có. Profile lưu các thiết lập mới.
Mobile: giữ cách kết nối Tailscale và mật khẩu V3.0 (README_V30.txt). Mở lại Safari sau khi cập nhật. Không chạy PC và mobile đồng thời.
Chưa tích hợp train LoRA, nhập ảnh đại diện hoặc đồng bộ profile PC/mobile. Ba góc vẫn dựa trên prompt. Đã kiểm tra cú pháp Python và graph giả lập; chưa chạy GPU/ComfyUI thực tế.
