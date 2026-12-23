# secrets/ — Bí mật, KHÔNG commit

Thư mục này chỉ giữ file README này trong git. Mọi file bí mật
khác đều bị `.gitignore` chặn. **Không bao giờ** commit mật khẩu,
PSK, token hay community SNMP.

## File cần tạo trên zbx-hn-01 (trước `docker compose up -d`)

| File | Nội dung | Cách tạo |
|---|---|---|
| `db_user` | Tên user DB, mặc định `zabbix` (1 dòng, không xuống dòng cuối càng tốt) | `printf 'zabbix' > secrets/db_user` |
| `db_password` | Mật khẩu DB cho user trên (1 dòng) | `openssl rand -base64 24 \| tr -d '\n' > secrets/db_password` |
| `zabbix_api_token` | API token cho `scripts/provision.py` (1 dòng) | Tạo trong web Zabbix: User settings → API tokens, một token riêng cho script, có hạn dùng, quyền tối thiểu |
| `syslog_ca.crt` | (Tùy chọn, trước go-live) CA của syslog-ng cho trap-shipper TLS | Copy từ hệ thống log |

Tạo xong: `chmod 600 secrets/*` (trừ README.md).

## File cần tạo trên zbx-kh-01 (khi chạy proxy, phase cuối)

| File | Nội dung | Cách tạo |
|---|---|---|
| `proxy_psk_identity` | Tên định danh PSK, ví dụ `zbx-kh-01` (1 dòng) | `printf 'zbx-kh-01' > secrets/proxy_psk_identity` |
| `proxy_psk` | Khóa PSK, chuỗi hex 64 ký tự (256-bit) | `openssl rand -hex 32 \| tr -d '\n' > secrets/proxy_psk` |

PSK trên proxy và PSK cấu hình cho proxy đó trong web Zabbix
(Administration → Proxies) phải giống nhau.

## Những thứ KHÔNG nằm trong thư mục này

- **Token bot Telegram và chat ID:** là secret macro của media
  type Telegram, cấu hình trong web Zabbix (Administration →
  Media types). Không để trong git, không để trong `.env`.
- **Community SNMP:** là secret macro `{$SNMP_COMMUNITY}` trong
  Zabbix (cấp host, đặt bằng API khi provision — `provision.py`
  KHÔNG tự đặt giá trị này, xem ghi chú trong script). Không để
  trong template YAML, không để trong CSV, không để trong file
  này — kể cả khi community hiện tại đang là giá trị mặc định
  của hãng. Giữ bí mật như mật khẩu: chỉ IP zbx-hn-01 /
  zbx-kh-01 và vùng quản trị được hỏi SNMP (ACL trên FortiGate
  và trên thiết bị).
- **Chứng chỉ HTTPS:** nằm trong `ssl/ssl.crt` + `ssl/ssl.key`
  (thư mục `ssl/`, cũng bị gitignore).

## Xoay bí mật

Đổi mật khẩu DB / PSK / token thì đổi cả hai đầu (file secrets
và cấu hình trong Zabbix), rồi recreate container liên quan.
Không sửa trực tiếp trong container đang chạy.
