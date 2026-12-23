# Hướng dẫn cài VTC-MON bằng Coolify (v4.7.13)

Cài VTC-MON như **1 app mới trong Coolify, cạnh app `vtc-log-dev`**,
cùng server `localhost`, project VTCLOG / environment `production`,
stack Compose riêng `vtc-zabbix` — không gộp chung với stack của
vtc-log, không sửa `docker-compose.yml` bản CLI.

File Compose dùng cho bản này: `docker-compose.coolify.yml`
(bản CLI `docker-compose.yml` vẫn là bản chính; bản Coolify chỉ
khác ở 3 điểm bắt buộc: bí mật bằng biến môi trường thay vì file,
web không publish 443, giữ nguyên 10051 và 162/udp).

> Không thao tác trên thiết bị phát sóng đang chạy. Mọi thử nghiệm
> làm trên thiết bị dự phòng hoặc dịch vụ thử, ngoài giờ cao điểm,
> có anh Dũng đồng ý.

## 0. Kiểm tra trước khi tạo app

1. Vào Coolify → **Servers** → server `localhost`: kiểm tra RAM
   và ổ còn trống. Zabbix cần khoảng **4 vCPU, 8–16 GB RAM,
   SSD 200–500 GB**, cộng với phần Wazuh của `vtc-log-dev` đang
   chạy chung máy. Không đủ tài nguyên thì đừng deploy — nâng
   máy hoặc tách máy trước.
2. Kiểm tra cổng trên host (Terminal của Coolify, hoặc SSH vào
   máy): cổng **443 đã bị proxy của Coolify chiếm** — đó là lý
   do bản Coolify không publish 443 cho web Zabbix. Cổng
   **10051** và **162/udp** phải còn trống (chưa có app nào khác
   dùng); nếu đã bị chiếm thì dừng lại, xử lý trùng cổng trước.
3. Đồng bộ NTP trên máy về hệ thống đồng bộ thời gian của
   Headend. Nếu không, timestamp của probe, Zabbix và hệ thống
   log lệch nhau và không đối chiếu được sự kiện.
4. Chuẩn bị sẵn: domain thật cho web Zabbix (ví dụ dưới đây
   dùng `zbx.vtctech.xyz` — **đây chỉ là ví dụ, điền domain
   thật của Dũng**), IP/hostname thật của syslog-ng, bot Telegram
   riêng cho Zabbix + chat ID nhóm KTCN (cần ở bước 7, chưa chặn
   bước deploy).

## 1. Tạo app mới trong Coolify

1. Mở Coolify (`coolify.vtctech.xyz`) → **Projects** → project
   **VTCLOG** → environment **production** (đúng màn hình đang
   có 1 resource `vtc-log-dev`).
2. Bấm **+ New Resource** (góc phải trên) → chọn **Application**.
3. Source: chọn GitHub (Public repository hoặc GitHub App đã
   nối) → repo **`ndung2006/VTC-MON`** → branch **`main`**.
   Repo này đang là public hay private thì chọn source tương ứng;
   nếu Coolify báo không thấy repo thì kiểm tra quyền GitHub App /
   deploy key trước, đừng sửa URL repo.
4. **Build Pack / Build strategy: Docker Compose.**
5. **Base Directory: `/`** (thư mục gốc của repo).
6. **Docker Compose Location: `/docker-compose.coolify.yml`**
   (không phải `/docker-compose.yml` — file đó là bản CLI, dùng
   secrets dạng file và publish 443, deploy qua Coolify sẽ lỗi).
7. Lưu cấu hình. **Chưa bấm Deploy.**

## 2. Đặt Compose deployment = Raw

Vào app vừa tạo → **Advanced** → **Docker compose** →
**Compose deployment** → chọn **Raw (deploy file as-is)**.

Bước này bắt buộc: ở chế độ mặc định Coolify sẽ tự sửa
ports/networks trong file Compose; ở chế độ Raw thì file
`docker-compose.coolify.yml` được áp dụng gần như nguyên vẹn,
giữ đúng publish `10051` và `162/udp`, giữ đúng 3 mạng
`zbx-backend` (internal) / `zbx-front` / `zbx-lan`.

## 3. Nhập Environment Variables

Vào app → **Environment Variables**. Nhập từng biến dưới đây.
**Không ghi giá trị thật vào tài liệu hay vào git** — chỉ nhập
trong giao diện Coolify, đánh dấu biến mật khẩu là Secret/Build
variable theo giao diện Coolify đang hiện.

| Biến | Bắt buộc? | Giá trị điền | Ghi chú |
|---|---|---|---|
| `POSTGRES_USER` | Không (mặc định `zabbix`) | `zabbix` | Tên user DB. |
| `POSTGRES_DB` | Không (mặc định `zabbix`) | `zabbix` | Tên DB. |
| `POSTGRES_PASSWORD` | **Bắt buộc** | Mật khẩu mạnh tự sinh (ví dụ `openssl rand -base64 24`) | **Không có giá trị mặc định.** Chưa đặt biến này thì Compose lỗi rõ ràng thay vì chạy với mật khẩu rỗng. Đánh dấu Secret. Sau này đổi mật khẩu thì đổi ở đây rồi Redeploy. |
| `SYSLOG_NG_HOST` | **Bắt buộc (điền IP thật)** | IP/hostname thật của syslog-ng | Để trống thì trap-shipper trỏ tới hostname `syslog-ng` (mặc định trong file) và sẽ không gửi được. Không tự đặt một IP "cho có". |
| `SYSLOG_NG_PORT` | Không (mặc định `601`) | `601` | Cổng syslog-ng. |
| `COMPOSE_PROJECT_NAME` | Không | `vtc-zabbix` | Tên project Compose riêng, tách khỏi `vtc-log`. Coolify có thể tự đặt tên project riêng của nó — nếu Coolify ghi đè thì cứ để Coolify quyết, không cần sửa. |
| `ZABBIX_URL` | Không (cho script, không phải cho Compose) | Ví dụ `https://zbx.vtctech.xyz/` (domain thật) | URL web/API để `scripts/provision.py` / `verify-zbx.py` gọi. Điền sau khi có domain ở bước 4 cũng được. |
| `ZABBIX_API_TOKEN_FILE` | Không | Giữ mặc định `secrets/zabbix_api_token` | Token tạo trong web Zabbix ở bước 8; script đọc từ file, không điền token vào đây. |

Các thứ **không** nhập ở đây:

- **Token bot Telegram và chat ID:** là secret macro của media
  type Telegram, cấu hình trong web Zabbix ở bước 7. Không để
  trong Environment Variables, không để trong git.
- **Community SNMP:** là secret macro `{$SNMP_COMMUNITY}` trong
  Zabbix (cấp host, đặt bằng API khi provision — `provision.py`
  không tự đặt giá trị này). Không để trong template, CSV hay
  Environment Variables — kể cả khi community hiện tại đang là
  giá trị mặc định của hãng.
- **PSK proxy Khánh Hòa:** chỉ dùng khi chạy
  `docker-compose.proxy.yml` ở phase cuối, không phải GĐA.

## 4. Gán Domain cho web Zabbix

Vào app → **Domains** → **Add domain**:

- **Service:** `zabbix-web`
- **Domain:** domain thật của Dũng, ví dụ `zbx.vtctech.xyz`
  (ví dụ — điền domain thật, đừng dùng domain ví dụ này nếu
  nó không phải domain của Dũng).
- **Internal port:** `8443` (cổng HTTPS trong container của
  image `zabbix-web-nginx-pgsql`; service này không publish
  cổng ra host, Coolify route từ proxy của nó tới 8443).
- Bật **Force HTTPS**.

Lưu ý: Coolify terminate TLS ở proxy của nó rồi mới route tới
8443; chứng chỉ trong `./ssl/ssl.crt` + `./ssl/ssl.key` vẫn cần
cho nginx trong container nghe 8443 (HTTPS nội bộ). Nếu chưa có
cert nội bộ thì image tự sinh cert tự ký để chạy thử — không
dùng cert đó cho vận hành thật.

**Không** gán domain cho các service khác. Trap UDP 162 và
server 10051 không đi qua proxy/domain của Coolify — chúng đi
thẳng host port đã publish trong file Compose.

## 5. Deploy

1. **Chưa bật Auto Deploy.** Deploy tay lần đầu, kiểm tra đạt
   rồi mới bật (xem bước 9).
2. Bấm **Deploy** trong app. Mở **Deployment Logs** và đợi hoàn
   tất. Lỗi thường gặp ở lần đầu:
   - `POSTGRES_PASSWORD must be set...` → quay lại bước 3,
     đặt `POSTGRES_PASSWORD` rồi Deploy lại.
   - Lỗi trùng cổng 443 → kiểm tra lại đã chọn đúng file
     `docker-compose.coolify.yml` và chế độ Raw chưa; file
     này không publish 443.
   - Container `zbx-postgres` unhealthy → xem log của nó trước,
     đừng restart cả stack vội.
3. Kiểm tra trong Coolify: app báo Running, các container
   `zbx-postgres`, `zbx-server`, `zbx-web`, `zbx-snmptraps`,
   `zbx-agent2`, `zbx-trap-shipper` đều đang chạy. Có thể kiểm
   tra bằng Terminal của Coolify trên server `localhost`:
   ```sh
   docker ps --format '{{.Names}} {{.Status}}'
   ```

## 6. Đăng nhập lần đầu

Vào domain đã gán ở bước 4 (ví dụ `https://zbx.vtctech.xyz`),
chỉ từ mạng quản trị `10.0.9.0/24` hoặc VPN. Đăng nhập
`Admin` / `zabbix`, rồi làm ngay:

1. Đổi mật khẩu Admin.
2. Tạo tài khoản quản trị riêng, vô hiệu hóa tài khoản `Admin`
   mặc định, tắt tài khoản `guest`.
3. Bật 2FA (TOTP) cho mọi tài khoản.

Sau đó: Zabbix tự tạo schema lần đầu chạy. Chạy script
TimescaleDB của Zabbix (`postgresql/timescaledb/schema.sql`) để
bật nén, đặt chính sách nén sau 7 ngày, và đặt Housekeeping
trong web: History 30 ngày, Trends 2 năm, sự kiện 1 năm. Kiểm
tra dung lượng DB sau 7 ngày chạy thật thay vì tin mặc định.

## 7. Telegram

Tạo bot riêng cho Zabbix, cấu hình media type Telegram trong
web (Administration → Media types) bằng token + chat ID dạng
secret macro, gửi tin thử tay và xác nhận nhóm KTCN nhận được
tin `[ZBX]`.

## 8. Provision host GĐA

GĐA chỉ provision FortiGate + switch đã có template có sẵn;
các template VTC* làm ở GĐB/GĐC, host thiếu template sẽ được
script bỏ qua và báo lỗi rõ ràng.

Tạo API token trong web (User settings → API tokens, một token
riêng cho script, có hạn dùng, quyền tối thiểu). Script
`provision.py` đọc token từ file `secrets/zabbix_api_token`
— file này không có trong git và không có trên host Coolify
theo mặc định, nên cần tạo file đó trong thư mục repo đã clone
của app trên host (dùng Terminal của Coolify trên server
`localhost`, tìm thư mục app rồi tạo file), hoặc chạy script
từ máy khác có checkout repo và trỏ `ZABBIX_URL` về domain
Zabbix. Cách nào cũng được, miễn token không commit vào git
và không dán vào log.

```sh
printf '<token>' > secrets/zabbix_api_token
chmod 600 secrets/zabbix_api_token
python3 scripts/provision.py --dry-run
python3 scripts/provision.py
```

## 9. Kiểm tra đầy đủ và bật Auto Deploy

Chạy kiểm tra (từ máy có checkout repo, hoặc Terminal trên host):

```sh
python3 scripts/verify-zbx.py --only-local
python3 scripts/verify-zbx.py
```

Kiểm tra tay GĐA: băng thông `wan1` của FortiGate hiện đúng
(khoảng 73 Mbps ra như net-poll đã đo); rút một cổng thử trên
switch → Telegram trong 2 phút (trigger Disaster/High dùng cửa
sổ ngắn, chỉ Average/Warning dùng cửa sổ 2–3 phút — xem P0-2
trong README).

Khi tất cả đạt thì mới bật **Auto Deploy** trong app Coolify.
Lưu ý: Auto Deploy sẽ redeploy mỗi lần push lên `main` — đừng
push thử lên `main` khi chưa muốn redeploy.

## 10. Sao lưu

Đặt `pg_dump` hằng ngày sang NAS ở chế độ chỉ ghi thêm, kèm
kho git cấu hình; thử khôi phục mỗi quý.

## MIB và chứng chỉ — đưa lên host sau deploy

Thư mục `./mibs` và `./ssl` trong repo chỉ có README (MIB của
hãng và cert không commit vào git). Sau lần deploy đầu, đưa MIB
vào `./mibs` và cert vào `./ssl/ssl.crt` + `./ssl/ssl.key` trong
thư mục repo đã clone của app trên host (dùng Terminal của
Coolify hoặc `docker cp` / scp tới đúng thư mục đó), rồi
Redeploy app để container nhận volume mới. **Đường dẫn thư mục
app đã clone trên host phụ thuộc vào Coolify (thường dưới
`/data/coolify/applications/<id-app>/...`) — kiểm tra bằng
Terminal trên server trước khi copy, đừng đoán đường dẫn.**
Nếu chưa có MIB/cert thì stack vẫn chạy được để thử (web dùng
cert tự ký của image, trap hiện OID số thay vì tên) — bổ sung
sau ở GĐB, không chặn GĐA.

## Luật FortiGate cần có (khai báo cụ thể theo IP, không any-any)

- zbx-hn-01 → các dải thiết bị: UDP 161 (SNMP), ICMP, TCP 10050
  (agent), các cổng dịch vụ cần kiểm tra (1433, HTTPS encoder...).
- Thiết bị → zbx-hn-01: UDP 162 (trap). Proxy Khánh Hòa →
  zbx-hn-01: TCP 10051.
- zbx-hn-01 → `api.telegram.org:443` (duy nhất ra Internet).
- Người dùng (10.0.9.0/24, VPN) → zbx-hn-01: TCP 443 (qua
  domain/proxy Coolify).
- **Dải `192.169.30.0/24` (Encoder, MSSQL) là dải public dùng
  nội bộ (đã chốt đúng ngày 23/12/2026): KHÔNG route/NAT ra
  Internet, KHÔNG sửa thành `192.168.30.x`.**

## Những gì KHÔNG làm qua Coolify

- **Không** dùng Coolify để quản lý stack `vtc-log` — đó là app
  riêng, đã chạy rồi, đừng động vào.
- **Không** bấm prune/clean trong Coolify khi stack này đang
  chạy — có thể dọn volume/network của Compose ngoài Coolify.
- **Không** để Coolify tự restart Docker hoặc update Docker mà
  không báo trước — stack Zabbix sẽ dừng theo.
- **Không** deploy bản proxy Khánh Hòa (`docker-compose.proxy.yml`)
  qua Coolify ở GĐA — proxy làm ở phase cuối, trên máy riêng tại
  trạm, sau nghiệm thu Hà Nội.
