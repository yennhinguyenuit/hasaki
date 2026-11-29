# Vị trí đặt tệp logo Hasaki

Hiện tại repo nhóm chưa có tệp ảnh logo Hasaki chính thức.

Khi có tệp logo Hasaki, hãy đặt đúng vào thư mục này với một trong các tên sau (ưu tiên từ trên xuống):

1. `branding/assets/hasaki-logo.svg` (khuyến nghị)
2. `branding/assets/hasaki-logo.png`
3. `branding/assets/hasaki-logo.jpg`
4. `branding/assets/hasaki-logo.webp`

Yêu cầu kỹ thuật để hiển thị đẹp trên cả sidebar mở và sidebar thu gọn:
- Nền trong suốt (SVG hoặc PNG).
- Tỷ lệ vuông (1:1, tối thiểu `64x64 px`) hoặc ngang gọn, vì `BrandLogo.vue` dùng `h-8 max-w-16 object-contain` (chiều cao tối đa `32px`, chiều rộng tối đa `64px`).

Sau khi đặt tệp logo vào đây, chạy lại `branding/apply-branding.ps1` để copy logo vào site và cập nhật `FCRM Settings.brand_logo`.
