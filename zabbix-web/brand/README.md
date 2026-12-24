# Thương hiệu web Zabbix — logo và favicon riêng

Logo và favicon Dũng gửi ngày 24/12/2026, dùng thay chữ ZABBIX trên trang đăng nhập và thanh bên.

## File

- `logo.svg` — logo rộng 960x280, hiển thị 228x66 trên trang đăng nhập (`BRAND_LOGO`).
- `logo-sidebar.svg` — cùng logo, hiển thị 182x53 khi thanh bên mở (`BRAND_LOGO_SIDEBAR`).
- `logo-compact.svg` — icon vuông 24x24 khi thanh bên thu gọn (`BRAND_LOGO_SIDEBAR_COMPACT`).
- `favicon.svg` — icon vuông 64x64, file gốc để vẽ `favicon.ico`.
- `favicon.ico` — icon vẽ lại từ `favicon.svg` bằng PIL, đủ 4 cỡ 16/32/48/64.
- `brand.conf.php` — cấu hình rebranding chính thức của Zabbix 7.0, trỏ tới 3 logo trên.

## Cách áp dụng

Không mount file từ repo vì Coolify không copy file vào thư mục app trên host. Entrypoint của `zabbix-web` trong cả hai file Compose tải 5 file brand từ raw GitHub về `/usr/share/zabbix/local/conf/` và `favicon.ico` về thư mục gốc của web trước khi chạy entrypoint gốc.

Đổi logo thì thay file trong thư mục này rồi Redeploy, không cần sửa entrypoint.
