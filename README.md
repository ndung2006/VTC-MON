# VTC-MON

Hệ thống giám sát Headend và uplink bằng **Zabbix** 7.0 LTS (Docker).

Zabbix trả lời một câu hỏi: chuỗi phát sóng có đang chạy bình thường
không, và nếu không thì hỏng ở khâu nào. Phát hiện sự cố trước khi
đối tác hoặc khán giả báo, khoanh vùng nhanh tới thiết bị lỗi, và
lưu lịch sử số liệu để phân tích sau.

- Giám sát: thiết bị Headend, uplink Hà Nội, trạm Khánh Hòa, mạng.
- Nhận SNMP trap; gom số liệu chất lượng luồng TS từ probe Bridge
  Technologies có sẵn; cảnh báo qua Telegram.
- Hệ thống riêng, chạy song song hệ thống log (Wazuh + syslog-ng).
- Zabbix KHÔNG làm SIEM, KHÔNG điều khiển thiết bị (SNMP chỉ đọc,
  tắt remote command), KHÔNG phân tích hình ảnh/âm thanh.

Tài liệu thiết kế gốc: `docs/nguon/he-thong-giam-sat-headend-uplink-bang-zabbix.docx`
Bản kiểm tra thiết kế: `docs/kiem-tra-thiet-ke-2026-12-23.md`

## Phiên bản đã chốt (GĐA)

| Thành phần | Phiên bản | Căn cứ |
|---|---|---|
| Zabbix (server, web, snmptraps, agent 2, proxy) | **7.0.33** | Bản vá LTS mới nhất lúc kiểm tra (21/12/2026). Hỗ trợ đầy đủ tới 30/06/2027, vá bảo mật tới 30/06/2029. |
| PostgreSQL | **16** | Theo image TimescaleDB; Zabbix 7.0.33 hỗ trợ PostgreSQL 13–19. |
| TimescaleDB (Community Edition) | **2.30.0** (`timescale/timescaledb:2.30.0-pg16`) | Zabbix 7.0.33 hỗ trợ TimescaleDB 2.13.0–2.32.X; 2.30 được hỗ trợ từ Zabbix 7.0.32 nên nằm chắc trong khoảng, không phải bản mới nhất chưa qua kiểm chứng. |
| Vector (trap-shipper) | **0.44.0-debian** | Xem ghi chú dưới. |

- KHÔNG dùng tag `latest`. KHÔNG dùng `AllowUnsupportedDBVersions`
  (`ZBX_ALLOWUNSUPPORTEDDBVERSIONS=0` — nếu cặp phiên bản lệch,
  server phải lỗi rõ ràng thay vì chạy với cờ này).
- Nâng một thành phần thì tra lại bảng tương thích của Zabbix
  (https://www.zabbix.com/documentation/7.0/en/manual/installation/requirements)
  rồi mới nâng thành phần còn lại. Không nâng TimescaleDB độc lập.
- Vector 0.44.0-debian: nếu `docker compose pull` báo không có tag
  này thì lấy bản vá 0.4x-debian mới nhất trên Docker Hub, cập nhật
  pin trong `docker-compose.yml` và ghi vào CHANGELOG — không đổi
  sang `latest`.

## Kiến trúc

- **zbx-hn-01** (Hà Nội): Zabbix server + web + PostgreSQL/
  TimescaleDB + snmptraps + agent 2 + trap-shipper. Chạy chung
  máy log (đã chốt) — cộng nhu cầu với Wazuh khi chốt cấu hình
  máy, project Compose riêng `vtc-zabbix`, tách khỏi `vtc-log`.
  Dự kiến 4 vCPU, 8–16 GB RAM, SSD 200–500 GB, Ubuntu Server 24.04.
- **zbx-kh-01** (Khánh Hòa, phase cuối): Zabbix proxy + snmptraps.
  2 vCPU, 2–4 GB RAM, 50 GB. Giữ số liệu khi mất kênh quang,
  đẩy bù khi nối lại (`ProxyBufferMode=disk`,
  `ProxyOfflineBuffer=24` giờ).
- Mạng Compose: `zbx-backend` (`internal: true`, chỉ nối
  postgres ↔ server ↔ web), `zbx-front` (web ↔ người dùng qua
  443), `zbx-lan` (server và trap-shipper đi ra ngoài).
  **Sửa so với bản thiết kế gốc:** backend internal một mình
  KHÔNG đủ — server còn phải đi ra dải thiết bị (SNMP/ICMP/TCP)
  và ra `api.telegram.org`, nên server gắn thêm `zbx-lan`.
  Đây là sửa bắt buộc, không phải tùy chọn.
- Đường ra Internet duy nhất: `api.telegram.org:443` (cảnh báo).
- Lưu lịch sử: History 30 ngày, Trends 2 năm, sự kiện/sự cố
  1 năm (đặt trong Housekeeping của Zabbix sau khi dựng).

## Cấu trúc repo

```
docker-compose.yml          # zbx-hn-01 (GĐA) — bản CLI, bản chính
docker-compose.coolify.yml  # zbx-hn-01 — bản Coolify (xem dưới)
docker-compose.proxy.yml    # zbx-kh-01 (phase cuối)
.env.example                # mẫu biến môi trường (không giá trị thật)
secrets/                    # bí mật — NGOÀI GIT, xem secrets/README.md
mibs/                       # MIB của hãng — không commit, xem mibs/README.md
ssl/                        # chứng chỉ HTTPS nội bộ — không commit
templates/                  # template VTC* (GĐB/GĐC)
inventory/thiet-bi.csv      # danh mục thiết bị (73 host; 27 host đã có IP)
scripts/
  provision.py              # đọc CSV, tạo/cập nhật host qua API (idempotent)
  verify-zbx.py             # kiểm tra GĐA, in ĐẠT/LỖI từng mục
trap-shipper/               # Vector: gửi một bản trap sang syslog-ng
bridges/                    # cầu nối serial / probe (làm sau)
docs/
  nguon/                    # file thiết kế gốc (docx)
  kiem-tra-thiet-ke-2026-12-23.md
  bao-mat-vtc-mon.md        # bảo mật: chặn API, giới hạn đăng nhập, vá 7.0.x, log về Wazuh
  CHANGELOG.md
```

## Bảo mật

- Tài liệu bảo mật: `docs/bao-mat-vtc-mon.md` (4 yêu cầu ngày
  24/12/2026: chặn `/api_jsonrpc.php` từ Internet, giới hạn
  số lần thử đăng nhập + chỉ cho IP Việt Nam vào, luôn cập
  nhật bản vá mới nhất dòng 7.0.x, đưa nhật ký truy cập về
  Wazuh).
- Zabbix đang ghim **7.0.33** — bản vá mới nhất dòng 7.0.x
  tính đến 24/12/2026, hỗ trợ đến 30/06/2029. Không nâng
  lên dòng 7.4 hay 8.0 khi chưa có quyết định riêng.
- Nhật ký nginx của `zabbix-web` được Vector chuyển về
  syslog-ng (192.168.90.10) cùng với trap, xem
  `trap-shipper/vector.toml` và `trap-shipper/README.md`.

## Bản Coolify

Muốn cài VTC-MON như 1 app mới trong Coolify v4.7.13, cạnh app
`vtc-log-dev`, cùng server `localhost`, project VTCLOG /
production thì dùng **bản Coolify**, không dùng bản CLI:

- File: `docker-compose.coolify.yml`
- Hướng dẫn từng bước trong giao diện Coolify:
  `docs/huong-dan-cai-dat-coolify.md`

Khác biệt duy nhất so với bản CLI (bản CLI
`docker-compose.yml` vẫn là bản chính, giữ nguyên):

1. **Không dùng Docker secrets dạng file** — mật khẩu DB đọc
   bằng biến môi trường `POSTGRES_PASSWORD` (nhập trong
   Environment Variables của Coolify). File secrets
   `./secrets/db_user` + `./secrets/db_password` không có
   trong git nên Coolify clone về sẽ thiếu.
2. **Web không publish cổng 443** — cổng 443 đã bị proxy của
   Coolify chiếm; Coolify route domain tới internal port 8443
   của service `zabbix-web`.
3. **Giữ nguyên publish 10051 và 162/udp** — proxy Coolify
   không route UDP, trap phải đi thẳng host port.

Trong Coolify chọn Build Pack **Docker Compose**, Base Directory
`/`, Docker Compose Location `/docker-compose.coolify.yml`,
Advanced → Compose deployment = **Raw**. **Không bật Auto Deploy
vội** — deploy tay lần đầu, kiểm tra đạt rồi mới bật.

## GĐA — Dựng nền trên zbx-hn-01 (từng bước, bản CLI)

> Không thao tác trên thiết bị phát sóng đang chạy. Mọi thử nghiệm
> làm trên thiết bị dự phòng hoặc dịch vụ thử, ngoài giờ cao điểm,
> có anh Dũng đồng ý.

1. Chuẩn bị máy: Ubuntu Server 24.04, Docker + Compose, NTP về hệ
   thống đồng bộ thời gian của Headend. Clone repo này về máy.
2. Tạo bí mật (xem `secrets/README.md`):
   ```sh
   cp .env.example .env
   printf 'zabbix' > secrets/db_user
   openssl rand -base64 24 | tr -d '\n' > secrets/db_password
   chmod 600 secrets/db_user secrets/db_password
   ```
   Đặt chứng chỉ HTTPS vào `ssl/ssl.crt` + `ssl/ssl.key`
   (chưa có thì image tự sinh cert tự ký để chạy thử — không
   dùng cert đó cho vận hành thật). Copy MIB vào `mibs/`.
3. Kiểm tra file local (chạy được ngay cả khi chưa có Docker):
   ```sh
   python3 scripts/verify-zbx.py --only-local
   ```
4. Dựng stack:
   ```sh
   docker compose pull
   docker compose up -d
   docker compose ps
   ```
5. Lần đầu vào web `https://zbx-hn-01/` (chỉ từ 10.0.9.0/24
   hoặc VPN): đăng nhập `Admin` / `zabbix`, **đổi mật khẩu ngay**,
   tạo tài khoản quản trị riêng rồi vô hiệu hóa tài khoản `Admin`
   mặc định, tắt tài khoản `guest`, bật 2FA (TOTP) cho mọi tài khoản.
6. Cơ sở dữ liệu: Zabbix tự tạo schema lần đầu chạy. Sau đó chạy
   script TimescaleDB của Zabbix
   (`postgresql/timescaledb/schema.sql`) để bật nén, đặt chính
   sách nén sau 7 ngày, và đặt Housekeeping (History 30 ngày,
   Trends 2 năm, sự kiện 1 năm) trong web. Kiểm tra dung lượng DB
   sau 7 ngày chạy thật thay vì tin mặc định.
7. Telegram: tạo bot riêng cho Zabbix, cấu hình media type
   Telegram trong web (token + chat ID là secret macro, không
   để trong git), gửi tin thử tay và xác nhận nhóm KTCN nhận
   được tin `[ZBX]`.
8. Provision host GĐA (chỉ FortiGate + switch đã có template
   có sẵn; các template VTC* làm ở GĐB/GĐC, host thiếu template
   sẽ được script bỏ qua và báo lỗi rõ ràng):
   ```sh
   # Tạo API token trong web (User settings -> API tokens, một
   # token riêng cho script, có hạn dùng) rồi lưu vào file:
   printf '<token>' > secrets/zabbix_api_token
   chmod 600 secrets/zabbix_api_token
   python3 scripts/provision.py --dry-run
   python3 scripts/provision.py
   ```
9. Kiểm tra đầy đủ:
   ```sh
   python3 scripts/verify-zbx.py
   ```
   Kiểm tra tay GĐA: băng thông `wan1` của FortiGate hiện đúng
   (khoảng 73 Mbps ra như net-poll đã đo); rút một cổng thử trên
   switch → Telegram trong 2 phút (lưu ý P0-2 dưới đây: trigger
   Disaster/High dùng cửa sổ ngắn, chỉ Average/Warning dùng cửa
   sổ 2–3 phút).
10. Sao lưu: `pg_dump` hằng ngày sang NAS (chế độ chỉ ghi thêm),
    kèm kho git cấu hình; thử khôi phục mỗi quý.

## Luật FortiGate cần có (khai báo cụ thể theo IP, không any-any)

- zbx-hn-01 → các dải thiết bị: UDP 161 (SNMP), ICMP, TCP 10050
  (agent), các cổng dịch vụ cần kiểm tra (1433, HTTPS encoder...).
- Thiết bị → zbx-hn-01: UDP 162 (trap). Proxy Khánh Hòa →
  zbx-hn-01: TCP 10051.
- zbx-hn-01 → `api.telegram.org:443` (duy nhất ra Internet).
- Người dùng (10.0.9.0/24, VPN) → zbx-hn-01: TCP 443.
- **Dải `192.169.30.0/24` (Encoder, MSSQL) là dải public dùng
  nội bộ (đã chốt đúng ngày 23/12/2026): KHÔNG route/NAT ra
  Internet, KHÔNG sửa thành `192.168.30.x`.**

## Các lỗi P0 đã áp dụng ở GĐA

| # | Nội dung | Trạng thái ở GĐA |
|---|---|---|
| P0-1 | Dải `192.169.30.x` | ĐÃ CHỐT ĐÚNG (user 23/12/2026). CSV giữ nguyên dải này; FortiGate không route/NAT ra ngoài. |
| P0-2 | Nghiệm thu mâu thuẫn chu kỳ đo | Ghi vào README này + CHANGELOG: trigger Disaster/High dùng cửa sổ ngắn (`last()`/`min(...,60s)`), chỉ Average/Warning dùng 2–3 phút; nghiệm thu mất kênh sửa thành ≤ 120 giây (hoặc rút `pidinfo` xuống 30 giây ở GĐC). Áp dụng khi viết trigger ở GĐB/GĐC. |
| P0-3 | Agent 2 không chạy trên Windows Server 2012 | CSV + `templates/README.md` ghi rõ: máy 2012 trở xuống dùng agent 1 hoặc chỉ ping + cổng. |
| P0-4 | Chưa ghim cặp phiên bản | Đã ghim: Zabbix 7.0.33 + TimescaleDB 2.30.0 + PostgreSQL 16 (xem bảng trên). |
| P0-5 | SNMPPollers chỉ có tác dụng với item `walk[]`/`get[]` | Ghi trong `docker-compose.yml` và `templates/README.md`: template mới bắt buộc dùng `walk[]`/`get[]`; đã bổ sung `StartAgentPollers` + `StartHTTPAgentPollers`. |
| P0-6 | Proxy chưa cấu hình bộ đệm offline | `docker-compose.proxy.yml`: `ProxyBufferMode=disk`, `ProxyOfflineBuffer=24`, volume SQLite persistent. |
| P0-7 | Community SNMP không được nằm trong template | `provision.py` không bao giờ đặt giá trị `{$SNMP_COMMUNITY}`; interface SNMP chỉ tham chiếu macro. Giá trị thật là secret macro trong Zabbix. |

## Ước tính tải (NVPS, sơ bộ — tinh chỉnh sau 2 tuần chạy thật)

- CSV hiện có 73 host, trong đó 27 host đã có IP (còn 46 host
  chờ KTCN điền). Với ~30 item/host ở chu kỳ 30–60 giây, 27 host
  cho khoảng 15–25 giá trị/giây; đủ 73 host thì khoảng 40–60
  giá trị/giây, chưa tính LLD nở ra theo cổng/dịch vụ/PID.
- Tham số khởi điểm trong Compose (`StartPollers=10`,
  `StartSNMPPollers=10`, `CacheSize=256M`,
  `HistoryCacheSize=128M`) có biên cho mức này. Khi LLD ở GĐB/GĐC
  làm số item tăng mạnh thì đo lại hàng đợi/poller trên dashboard
  Sức khỏe Zabbix rồi mới tăng.

## Việc CẦN user / KTCN cung cấp trước khi deploy thật

- [x] Xác nhận dải IP: đúng là `192.169.30.x` (chốt 23/12/2026).
- [ ] Cấu hình thật máy zbx-hn-01 (CPU/RAM/ổ) để chia tài nguyên
      với máy log (Wazuh).
- [ ] Danh mục IP đầy đủ — CSV hiện còn 46/73 host chưa có IP
      (Mux, NMX, CA, PSI/SI, NAS, NTP, switch, upconverter,
      TWTA, ACU, thiết bị C-band, toàn bộ trạm Khánh Hòa).
- [ ] Danh sách cặp chính/dự phòng (1+1, 4+1) và bên nào đang
      là chính; người nhận leo thang khi Disaster 20 phút
      không ai Ack (chat ID / user ID Telegram).
- [ ] Ngưỡng vận hành: công suất ra TWTA bình thường, công suất
      phản xạ tối đa, MER tối thiểu, bitrate tối thiểu từng kênh,
      nhiệt độ tối đa từng loại thiết bị.
- [ ] MIB còn thiếu: Electra X2, Tandberg SM-6620, UT-4514,
      TWTA CPI, Bridge Technologies 5.3 (hoặc lịch `snmpwalk`
      trên thiết bị dự phòng).
- [ ] Thiết bị uplink có Ethernet kèm IP; upconverter/TWTA/ACU
      có Ethernet không hay chỉ serial; tài liệu giao thức M&C
      cho thiết bị serial.
- [ ] Bot Telegram riêng cho Zabbix + chat ID nhóm KTCN;
      IP/hostname syslog-ng cho trap-shipper
      (`SYSLOG_NG_HOST`/`SYSLOG_NG_PORT` trong `.env`).
- [ ] Chứng chỉ HTTPS nội bộ cho web (`ssl/ssl.crt` + `ssl/key`),
      CA của syslog-ng để bật TLS cho trap-shipper trước go-live.
- [ ] Mẫu XML thật của probe Bridge (`status`, `alarms`,
      `etrdata`, `pidinfo`); luồng nào dùng thật, luồng nào tắt
      giám sát (cần ở GĐC, chưa chặn GĐA).

## Giới hạn đã biết ở GĐA (không giấu)

- Zabbix server là điểm lỗi đơn: chết là mất hết cảnh báo.
  Dead-man switch (kiểm tra Zabbix từ bên ngoài, báo khi Zabbix
  im lặng) chưa có ở GĐA — làm ở GĐE hoặc ngay khi có thể.
- Telegram là kênh cảnh báo duy nhất, chung đường ra Internet
  với hệ thống log. Chưa có kênh dự phòng (SMS/gọi điện).
- Trap-shipper đang gửi TCP không mã hóa tới syslog-ng; bật TLS
  trước go-live (xem `trap-shipper/README.md`).
- `verify-zbx.py` chưa kiểm tra được: tin Telegram thật (gửi tay
  trong web), trap hiện tên (cần MIB + trap thật, GĐB), và
  khôi phục từ `pg_dump` (diễn tập ở GĐE).
- Docker không có sẵn trên máy làm GĐA này nên `docker compose
  config` chưa chạy được ở đây — chạy `verify-zbx.py` đầy đủ
  trên zbx-hn-01 trước khi coi GĐA là xong.
