import customtkinter as ctk
import fitz  # PyMuPDF
import io
import os
from PIL import Image

# =========================================================================
# GIAO DIỆN VÀ LOGIC PREVIEW BẰNG CUSTOMTKINTER VÀ PYMUPDF
# =========================================================================
class ExamBuilderApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Ứng dụng Soạn Đề & Test Preview PyMuPDF")
        self.geometry("1150x850")
        ctk.set_appearance_mode("System")

        # Chia giao diện làm 2 cột
        self.grid_columnconfigure(0, weight=1)  # Cột trái (Điều khiển)
        self.grid_columnconfigure(1, weight=3)  # Cột phải (Khung hiển thị)
        self.grid_rowconfigure(0, weight=1)

        # ---- BẢNG ĐIỀU KHIỂN (BÊN TRÁI) ----
        self.frame_controls = ctk.CTkFrame(self)
        self.frame_controls.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        self.lbl_title = ctk.CTkLabel(self.frame_controls, text="CÀI ĐẶT ĐỀ THI", font=("Arial", 18, "bold"))
        self.lbl_title.pack(pady=20)

        # Khôi phục các nút hàm số toán học cơ bản
        self.lbl_functions = ctk.CTkLabel(self.frame_controls, text="Hàm số cơ bản:")
        self.lbl_functions.pack(pady=(10, 0))

        self.frame_math_btns = ctk.CTkFrame(self.frame_controls, fg_color="transparent")
        self.frame_math_btns.pack(pady=10)

        self.btn_sin = ctk.CTkButton(self.frame_math_btns, text="sin", width=60)
        self.btn_sin.grid(row=0, column=0, padx=5)

        self.btn_cos = ctk.CTkButton(self.frame_math_btns, text="cos", width=60)
        self.btn_cos.grid(row=0, column=1, padx=5)

        self.btn_tan = ctk.CTkButton(self.frame_math_btns, text="tan", width=60)
        self.btn_tan.grid(row=0, column=2, padx=5)

        self.lbl_num_q = ctk.CTkLabel(self.frame_controls, text="Số lượng câu hỏi (Tối đa 5):")
        self.lbl_num_q.pack(pady=(20, 0))
        
        self.slider_num_q = ctk.CTkSlider(self.frame_controls, from_=1, to=5, number_of_steps=4, command=self.update_slider_lbl)
        self.slider_num_q.set(4)
        self.slider_num_q.pack(pady=10)
        
        self.lbl_slider_val = ctk.CTkLabel(self.frame_controls, text="4 câu")
        self.lbl_slider_val.pack()

        # Nút bấm để test preview (Bỏ qua khâu LaTeX, chọn thẳng file PDF)
        self.btn_test_preview = ctk.CTkButton(
            self.frame_controls, 
            text="Chọn file PDF để Test Preview", 
            command=self.test_pymupdf_preview, 
            height=45,
            fg_color="#2FA572", 
            hover_color="#106A43"
        )
        self.btn_test_preview.pack(pady=40)

        self.lbl_status = ctk.CTkLabel(self.frame_controls, text="Trạng thái: Sẵn sàng", text_color="gray")
        self.lbl_status.pack(side="bottom", pady=20)

        # ---- KHU VỰC PREVIEW PDF (BÊN PHẢI) ----
        self.frame_preview = ctk.CTkScrollableFrame(self)
        self.frame_preview.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        self.lbl_preview_img = ctk.CTkLabel(self.frame_preview, text="Bản xem trước đề thi sẽ hiển thị ở đây.")
        self.lbl_preview_img.pack(expand=True, fill="both", pady=20)

    def update_slider_lbl(self, value):
        self.lbl_slider_val.configure(text=f"{int(value)} câu")

    def test_pymupdf_preview(self):
        """Hàm test thuần túy sức mạnh của PyMuPDF bằng cách chọn một file PDF bất kỳ trên máy"""
        file_path = ctk.filedialog.askopenfilename(
            title="Chọn file PDF để test",
            filetypes=[("PDF Files", "*.pdf")]
        )

        if not file_path:
            return  # Người dùng hủy chọn file

        self.lbl_status.configure(text="Trạng thái: Đang render PDF...", text_color="orange")
        self.update() 

        try:
            # 1. Dùng PyMuPDF mở file
            doc = fitz.open(file_path)
            
            # 2. Lấy trang đầu tiên
            page = doc.load_page(0) 
            
            # 3. Render ảnh với DPI 150 để đảm bảo độ nét
            pix = page.get_pixmap(dpi=150)
            img_data = pix.tobytes("png")
            doc.close()
            
            # 4. Đưa qua PIL để xử lý
            pil_img = Image.open(io.BytesIO(img_data))
            
            # 5. Tính toán kích thước hiển thị theo chuẩn tỉ lệ giấy
            target_width = 700
            target_height = int(target_width * (pil_img.height / pil_img.width))
            
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(target_width, target_height))
            
            # 6. Cập nhật lên UI
            self.lbl_preview_img.configure(image=ctk_img, text="")
            self.lbl_preview_img.image = ctk_img  # Giữ reference để không bị Garbage Collector xóa mất
            
            file_name = os.path.basename(file_path)
            self.lbl_status.configure(text=f"Trạng thái: Đã render thành công {file_name}!", text_color="green")

        except Exception as e:
            self.lbl_status.configure(text="Lỗi trong quá trình render PDF!", text_color="red")
            print(f"Chi tiết lỗi PyMuPDF: {e}")

if __name__ == "__main__":
    app = ExamBuilderApp()
    app.mainloop()