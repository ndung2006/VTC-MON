# CHANGELOG — VTC-MON

## GĐA — Dựng nền (2026-12-23)

Lần đầu viết file. Chưa deploy lên máy thật nào; chưa commit/push
là việc của bước sau. Docker không có sẵn trên máy làm GĐA nên
`docker compose config` chưa chạy được ở đây (xem verify).

### Thêm mới

- `docker-compose.yml` — stack zbx-hn-01: postgres TimescaleDB,
  zabbix-server, zabbix-web (HTTPS 443, Asia/Ho_Chi_Minh),
  zabbix-snmptraps (162/udp → 1162), zabbix-agent2 tự giám sát,
  trap-shipper (Vector). Healthcheck + restart: unless-stopped +
  giới hạn RAM/CPU từng service. Mạng zbx-backend (internal),
  zbx-front, zbx-lan.
- `docker-compose.proxy.yml` — proxy zbx-kh-01 (phase cuối):
  zabbix-proxy-sqlite3 active + PSK, snmptraps tại trạm,
  `ProxyBufferMode=disk`, `ProxyOfflineBuffer=24`.
- `.env.example` — mẫu biến môi trường, không giá trị thật.
- `secrets/README.md` + `.gitignore` — bí mật ngoài git
  (db_password, PSK, API token, Telegram, SNMP community).
- `inventory/thiet-bi.csv` — 73 host (27 host đã có IP, 46 host
  chờ KTCN điền). Dải Encoder/MSSQL giữ `192.169.30.x` (đã chốt).
- `scripts/provision.py` — provision host qua Zabbix API,
  idempotent, dry-run, token đọc từ file, không đặt giá trị
  `{$SNMP_COMMUNITY}`.
- `scripts/verify-zbx.py` — kiểm tra GĐA, in ĐẠT/LỖI từng mục
  (`--only-local` kiểm tra chỉ file local).
- `trap-shipper/vector.toml` + `trap-shipper/README.md` — Vector
  đọc `snmptraps.log` có checkpoint (chống mất/trùng khi rotate),
  gửi một bản sang syslog-ng.
- `mibs/README.md`, `ssl/README.md`, `templates/README.md`,
  `bridges/README.md` — chỗ để MIB, chứng chỉ, template, cầu nối.
- `README.md` — viết lại từ đầu (sửa typo "Zabrix" → "Zabbix"),
  hướng dẫn dựng GĐA, bảng P0, danh sách cần user/KTCN cung cấp.

### Cặp phiên bản đã ghim

Zabbix **7.0.33** + PostgreSQL **16** + TimescaleDB **2.30.0**
(`timescale/timescaledb:2.30.0-pg16`) + Vector **0.44.0-debian**.
Căn cứ: Zabbix 7.0.33 (21/12/2026) hỗ trợ TimescaleDB
2.13.0–2.32.X; 2.30 được hỗ trợ từ 7.0.32. Không dùng latest,
không dùng `AllowUnsupportedDBVersions` (= 0).

### P0 đã áp dụng (theo docs/kiem-tra-thiet-ke-2026-12-23.md)

- P0-1: `192.169.30.x` đã chốt đúng — giữ nguyên trong CSV.
- P0-2: ghi rõ cửa sổ trigger theo mức (Disaster/High ngắn,
  Average/Warning 2–3 phút) và nghiệm thu mất kênh ≤ 120 giây;
  áp dụng khi viết trigger ở GĐB/GĐC.
- P0-3: máy Windows ≤ 2012 dùng agent 1 hoặc chỉ ping + cổng
  (ghi trong CSV + templates/README.md).
- P0-4: ghim cặp phiên bản (xem trên).
- P0-5: item SNMP mới bắt buộc `walk[]`/`get[]`; bổ sung
  `StartAgentPollers` + `StartHTTPAgentPollers`.
- P0-6: proxy buffer offline 24 giờ, disk, volume persistent.
- P0-7: community SNMP là secret macro, không nằm trong
  template/CSV/git; `provision.py` không đặt giá trị của nó.

### Sửa so với bản thiết kế gốc

- Server gắn thêm mạng `zbx-lan`: mạng backend `internal: true`
  một mình không đủ để server đi ra dải thiết bị và
  `api.telegram.org`. Ghi rõ trong `docker-compose.yml` và README.
- Trap-shipper chọn **Vector** (thay vì rsyslog), cấu hình rõ
  checkpoint + fingerprint device/inode để chống mất/trùng trap
  khi rotate. TLS tới syslog-ng đang tắt ở GĐA, bật trước go-live.

### Chưa làm (GĐB trở đi)

- Template VTC* (ProView, ProStream, Electra X2, DM240, CA,
  Bridge Probe...), media type Telegram + action leo thang,
  dashboard/bản đồ, backup.sh, import/export template.
- Dead-man switch cho chính Zabbix (P1-1), kênh cảnh báo dự
  phòng ngoài Telegram (P1-2).
