# Kiểm tra thiết kế hệ thống giám sát Headend và uplink bằng Zabbix

- Ngày kiểm tra: 2026-12-23
- Tài liệu gốc: `docs/nguon/he-thong-giam-sat-headend-uplink-bang-zabbix.docx`
  (bản brainstorm ngày 23/12/2026, tác giả Nguyễn Ngọc Dũng)
- Phạm vi kiểm tra: toàn bộ thiết kế trong file gốc — mục tiêu/phạm vi,
  danh mục thiết bị, kiến trúc Docker, template/item/trigger, tích hợp
  probe Bridge Technologies, SNMP trap, cảnh báo Telegram, bảo mật,
  lộ trình 5 giai đoạn và tiêu chí nghiệm thu.
- Cách kiểm tra: đối chiếu nội bộ trong tài liệu + đối chiếu với tài liệu
  chính thức Zabbix 7.0 LTS (xem mục Nguồn kiểm chứng ở cuối).

## Kết luận chung

**Thiết kế tốt, mạch lạc, đủ để bắt đầu GĐA sau khi sửa các lỗi P0.
Chưa đủ để code hàng loạt template / provision thiết bị.**

Điểm đúng lớn nhất của thiết kế: phân vai rõ 3 hệ thống
(Zabbix = thiết bị/mạng có chạy không, probe Bridge = luồng TS có lỗi
không, Wazuh + syslog-ng = log/an ninh), nguyên tắc chỉ đọc
(SNMP read-only, không remote command), mọi thứ khai báo bằng file
trong git, và cặp chính/dự phòng được xử lý như một thực thể
(một bên lỗi = High, cả hai lỗi = Disaster).

Rủi ro lớn nhất không nằm ở Zabbix, mà ở **dữ liệu đầu vào chưa chốt**:
IP, MIB, ngưỡng vận hành, danh sách cặp 1+1 và người leo thang.
Nếu code template trước khi chốt các thứ này thì sẽ phải sửa lại
hàng loạt — đúng như thiết kế đã tự nhận ở mục “Câu hỏi cần chốt”.

Thời gian 6–9 tuần cho một người là **lạc quan**. GĐD (uplink, tuần
4–7) chứa phần chưa biết lớn nhất là thiết bị chỉ có cổng nối tiếp
(chưa có tài liệu giao thức M&C của hãng). Nên tách serial ra khỏi
đường găng của GĐD, xem mục Lộ trình.

## Điểm mạnh (giữ nguyên)

1. Phạm vi Zabbix được giới hạn đúng: không làm SIEM, không điều khiển
   thiết bị, không phân tích hình ảnh/âm thanh. Probe làm việc của probe.
2. Trap chỉ là lớp báo nhanh; bảng cảnh báo đang có
   (`scCmnRaisedAlarmsTable`, thăm dò mỗi 60 giây) mới là trạng thái
   đúng — phòng trường hợp trap UDP bị mất. Đây là quyết định đúng.
3. Một đường trap vào duy nhất, trap-shipper gửi thêm một bản sang
   hệ thống log. Không cấu hình thiết bị gửi trap tới hai nơi.
4. Thiết bị legacy (Windows XP/2003, Server 2012, UPC Glowlink)
   chỉ ping + kiểm tra cổng từ ngoài, không cài gì lên máy. Đúng.
5. Probe Bridge: chọn XML qua HTTP agent làm nguồn chính, SNMP trap
   làm lớp báo nhanh bổ sung, chỉ viết script cầu nối khi cả hai
   không đủ. Đúng thứ tự ưu tiên, và đã liệt kê đúng các điểm XML
   cần dùng (`status`, `alarms`, `etrdata`, `pidinfo`).
6. Dọn probe trước khi nối Zabbix (đồng hồ lệch, cảnh báo Active
   đang tồn đọng, SAT1/ASI đỏ) — nếu không dọn thì ngày đầu sẽ
   bắn hàng chục cảnh báo. Thiết kế đã nêu đúng việc này.
7. Nghiệm thu có số đo cụ thể (độ phủ ≥ 95%, thời gian phát hiện,
   chống báo dồn, khôi phục ≤ 2 giờ, cấu hình trong git).
   Chỉ có 2 số đo đang mâu thuẫn với chu kỳ đo/trigger, xem P0-2.

## P0 — Phải sửa trước khi bắt đầu GĐA

### P0-1. Dải IP `192.169.30.x` — ĐÃ CHỐT ĐÚNG (21:20 ngày 23/12/2026)

- File gốc ghi Encoder Electra X2 `192.169.30.101–113` và MSSQL
  `192.169.30.150–151`. User xác nhận ngày 23/12/2026:
  **đúng là `192.169.30.x`, không phải gõ sai thành `192.168.30.x`**.
- Lưu ý còn lại, không phải lỗi: `192.169.0.0/16` là dải
  **public**, không phải dải private (RFC 1918 là `192.168.0.0/16`),
  trong khi mọi subnet khác trong thiết kế đều là `192.168.x`
  (Headend `.20`, uplink `.40`, FortiGate `.90`).
- **Việc cần làm ở GĐA:** ghi rõ dải này vào tài liệu mạng
  (đang dùng dải public nội bộ, không route ra Internet),
  kiểm tra FortiGate/switch không NAT hoặc route nhầm
  `192.169.30.0/24` ra ngoài, và dùng đúng dải này trong
  `inventory/thiet-bi.csv`. Không sửa thành `192.168.30.x`.

### P0-2. Tiêu chí nghiệm thu mâu thuẫn với chu kỳ đo và chống chập chờn

| Tiêu chí trong file gốc | Vấn đề |
|---|---|
| Mất kênh → Telegram Disaster ≤ 60 giây | `pidinfo` thăm dò mỗi 60 giây, trigger “bitrate = 0 trong 30 giây”. Từ lúc kênh mất tới lúc Telegram tới nơi, trong trường hợp xấu là 60 giây (chờ kỳ đo) + 30 giây (trigger) + xử lý/gửi. Không bảo đảm ≤ 60 giây. |
| Rút mạng một thiết bị → Telegram ≤ 2 phút | ICMP mỗi 30 giây, nhưng mục chống chập chờn yêu cầu trigger dùng `min(...,2m)` / `max(...,3m)`. Cộng dồn là 2–3,5 phút. |
| GĐA: rút một cổng switch → Telegram trong 2 phút | Cùng mâu thuẫn trên, nếu trigger cổng cũng dùng cửa sổ 2–3 phút. |

- **Sửa:** hoặc rút chu kỳ đo của luồng TS xuống 30 giây
  (`status`/`pidinfo`) và chấp nhận nghiệm thu mất kênh ≤ 90–120 giây;
  hoặc giữ chu kỳ 60 giây và sửa nghiệm thu thành ≤ 120 giây.
  Tương tự, trigger Disaster/High dùng cửa sổ ngắn (ví dụ
  `last()`/`min(...,60s)`), chỉ trigger Average/Warning mới dùng
  cửa sổ 2–3 phút. Ghi rõ cửa sổ cho từng mức trong bảng trigger,
  đừng để một quy tắc chống chập chờn chung áp cho mọi mức.

### P0-3. Zabbix agent 2 không chạy được trên Windows Server 2012

- File gốc ghi NMX (Windows Server 2012) “agent chỉ sau khi thử
  trên bản clone”, CA “Zabbix agent 2 (nếu OS cho phép)”.
- Tài liệu Zabbix: agent 2 biên dịch bằng Go được hỗ trợ, từ
  Go 1.21 trở đi yêu cầu tối thiểu **Windows 10 / Server 2016**;
  từ Zabbix 6.4.12, agent 2 không còn hỗ trợ Server 2012.
  Agent 1 (cổ điển) thì vẫn hỗ trợ từ XP/2003 trở lên.
- **Sửa:** NMX Server 2012 và mọi máy CA chạy Windows cũ hơn
  2016: dùng **Zabbix agent 1** hoặc giữ nguyên chỉ ping + cổng.
  Ghi rõ trong bảng thiết bị: máy nào dùng agent 1, máy nào
  dùng agent 2, máy nào không cài agent. Đừng để “thử agent 2”
  thành một bước thử mà kết quả đã biết trước là không chạy.

### P0-4. Chưa ghim cặp phiên bản Zabbix + TimescaleDB

- File gốc ghi image `timescale/timescaledb (PostgreSQL 16)`
  và `zabbix/...:ubuntu-7.0.x`, không ghim số cụ thể.
- Zabbix 7.0 hỗ trợ PostgreSQL 13–19 tùy bản vá 7.0.x, và
  TimescaleDB 2.13–2.32 tùy bản vá; dùng TimescaleDB mới hơn
  mức bản 7.0.x đó hỗ trợ thì server cảnh báo mismatch và chỉ
  chạy được với `AllowUnsupportedDBVersions=1` (không nên dùng
  ở production).
- **Sửa:** GĐA phải chốt một cặp cụ thể, ví dụ
  “Zabbix 7.0.<patch> + TimescaleDB 2.<x> + PostgreSQL 16”,
  tra bảng tương thích theo đúng bản vá đó, ghim tag image
  và hold package để `apt upgrade` không tự nâng lệch.
  Ghi cặp này vào README của repo, không để trong đầu người làm.

### P0-5. `StartSNMPPollers=10` chỉ có tác dụng với item SNMP kiểu mới

- File gốc ghi `ZBX_STARTSNMPPOLLERS=10 (nếu bản 7.0.x hỗ trợ
  poller SNMP bất đồng bộ)`. Đã kiểm chứng: **Zabbix 7.0 có**
  poller SNMP bất đồng bộ, tham số `StartSNMPPollers`, và
  `MaxConcurrentChecksPerPoller` (tối đa 1000 check đồng thời
  mỗi poller). Nhưng chỉ item SNMP viết theo cú pháp mới
  `walk[OID]` / `get[OID]` mới đi qua poller này; item dùng
  OID kiểu cũ vẫn đi qua poller đồng bộ `StartPollers`.
- **Sửa:** bỏ chữ “nếu” trong thiết kế; quy định trong chuẩn
  viết template: item SNMP mới dùng `walk[]`/`get[]`.
  Đồng thời bổ sung `StartAgentPollers` và
  `StartHTTPAgentPollers` (mặc định mỗi loại là 1) vì item
  HTTP agent của probe Bridge đi qua HTTP agent poller —
  hiện thiết kế chưa nhắc tới tham số này.

### P0-6. Proxy Khánh Hòa: chưa cấu hình bộ đệm offline

- File gốc yêu cầu “mất kênh 30 phút không mất số liệu” nhưng
  không cấu hình `ProxyBufferMode`, `ProxyOfflineBuffer`,
  `ProxyLocalBuffer` cho `zbx-kh-01`.
- Mặc định của Zabbix 7.0: `ProxyOfflineBuffer` chỉ **1 giờ**
  (phạm vi 1–720 giờ), `ProxyBufferMode` mặc định `disk`.
  30 phút thì vừa trong mặc định, nhưng không có biên an toàn,
  và volume SQLite của proxy chưa được ghi là persistent.
- **Sửa:** cấu hình rõ trong `docker-compose.proxy.yml`:
  `ProxyBufferMode=disk`, `ProxyOfflineBuffer` tối thiểu 24 giờ
  (đủ cho một sự cố kênh quang kéo dài + thời gian đẩy bù),
  volume SQLite persistent, `HistoryCacheSize` riêng cho proxy.
  Kiểm tra nghiệm thu phải kiểm cả **dấu thời gian gốc** của
  mẫu sau khi đẩy bù, không chỉ kiểm “có đủ số lượng mẫu”.

### P0-7. Community SNMP `public` không được nằm trong template export

- File gốc ghi macro `{$SNMP_COMMUNITY}` (hiện là `public`)
  “để ở cấp template, ghi đè được theo host”.
- Template export ra YAML trong git sẽ mang theo giá trị macro
  nếu để ở cấp template. Community là bí mật, giống mật khẩu DB
  và token Telegram — file gốc đã đúng khi yêu cầu các bí mật
  kia để ngoài git bằng `*_FILE`.
- **Sửa:** community SNMP dùng secret macro của Zabbix
  (macro bí mật / vault) hoặc để ở cấp host bằng API khi
  provision, không commit giá trị vào `templates/*.yaml`.
  Tương tự, kiểm tra lại rằng `export-templates.py` không
  xuất lọt secret macro ra git.

## P1 — Rủi ro kiến trúc, cần quyết trước hoặc trong GĐA/GĐB

### P1-1. Chính Zabbix server là điểm lỗi đơn (SPOF)

- `zbx-hn-01` chết thì mất toàn bộ giám sát + cảnh báo, đúng lúc
  cần nó nhất. Thiết kế có sao lưu `pg_dump` hằng ngày và khôi
  phục ≤ 2 giờ, nhưng 2 giờ mù giám sát trong ca phát sóng là
  dài, và không có cơ chế nào phát hiện “Zabbix đã chết”.
- **Đề xuất:** thêm “giám sát cho hệ thống giám sát” — ít nhất
  một heartbeat từ bên ngoài (ví dụ hệ thống log hoặc một cron
  độc lập kiểm tra Zabbix API/web và gửi Telegram nếu Zabbix
  im lặng quá N phút), và ghi rõ RTO/RPO cho Zabbix trong
  tài liệu vận hành. HA thật cho Zabbix server (active/passive)
  là việc lớn, có thể để sau go-live, nhưng dead-man switch
  thì nên có từ GĐA.

### P1-2. Telegram là kênh cảnh báo duy nhất, chung một đường ra Internet

- Mọi cảnh báo Disaster/High đều qua `api.telegram.org:443`,
  qua FortiGate. Nếu đường Internet, FortiGate, hoặc Telegram
  lỗi thì leo thang “nhắn riêng trưởng phòng KTCN” cũng chết
  theo, vì cùng một kênh.
- Hệ thống log dùng chung nhóm Telegram nên cũng không phải
  kênh dự phòng độc lập nếu cùng đường ra.
- **Đề xuất:** ghi rõ giới hạn này trong thiết kế và quyết định
  có cần kênh dự phòng không (SMS/gọi điện qua một đường khác,
  hoặc ít nhất một cảnh báo tại chỗ trên dashboard/màn hình
  trực). Ít nhất, test định kỳ “Telegram chết thì ai biết”.

### P1-3. Chạy chung máy với hệ thống log (Wazuh)

- File gốc đã chốt `zbx-hn-01` chạy chung máy log, cộng tài
  nguyên với Wazuh, đặt giới hạn RAM/CPU cho từng container.
  Nhưng cấu hình thật của máy (CPU/RAM/ổ) vẫn là câu hỏi mở.
- **Đề xuất:** GĐA chưa chốt được sizing Zabbix thì đừng chốt
  sizing máy. Cần ước tính NVPS trước: số item × tần suất đo.
  LLD theo cổng / đầu vào / dịch vụ / PID có thể đẩy số item
  từ vài trăm lên vài nghìn — lúc đó `CacheSize=256M`,
  `HistoryCacheSize=128M`, `StartPollers=10` có thể thiếu.
  Làm một bảng ước tính NVPS ở GĐA, rồi mới chốt RAM/CPU
  và giới hạn container.

### P1-4. Thiết bị serial là ẩn số lớn nhất của lịch trình

- Upconverter, TWTA, ACU có thể chỉ có RS-232/485. Cần bộ
  chuyển Moxa NPort + script đọc giao thức M&C riêng của
  từng hãng, mà tài liệu giao thức hiện chưa có trong tay.
- **Đề xuất:** tách làm 2 mốc: GĐD-1 = uplink SNMP được
  (điều chế, thiết bị có Ethernet); GĐD-2 = serial, chỉ bắt
  đầu sau khi có tài liệu giao thức + một thiết bị mẫu để thử.
  Đừng để GĐD-2 chặn nghiệm thu Hà Nội. Đây cũng là lý do
  thời gian 6–9 tuần nên đọc là “6–9 tuần cho phần SNMP +
  probe”, chưa tính serial.

### P1-5. Nén/xóa lịch sử TimescaleDB không tự chạy

- File gốc ghi “TimescaleDB tự nén dữ liệu cũ hơn 7 ngày và
  xóa theo hạn”. Chính sách nén (compression policy) và
  chunk interval không phải mặc định tự có — phải cấu hình
  khi chạy script TimescaleDB của Zabbix, và việc xóa vẫn do
  Housekeeping của Zabbix.
- **Sửa:** ghi rõ trong GĐA: bật compression cho bảng nào,
  sau bao nhiêu ngày, và kiểm tra bằng một lần đo thật
  (dung lượng DB sau 7 ngày) thay vì tin mặc định.

### P1-6. Trap-shipper: cần thiết kế rõ hơn một dòng

- Ba bên cùng đọc một file trap (server Zabbix, trap-shipper,
  và file xoay vòng của container snmptraps) là chỗ dễ mất
  hoặc trùng trap nếu cấu hình đọc file không đúng
  (đọc từ đầu file mỗi lần, file rotate, trap đến đúng lúc
  rotate).
- **Đề xuất:** GĐA ghi rõ cơ chế: shipper đọc bằng tail
  có nhớ vị trí (offset) hay đọc theo file mới, xử lý rotate
  thế nào, và test bằng cách bắn trap thử rồi đếm ở cả hai
  đầu (Zabbix nhận 1, syslog-ng nhận 1, cùng IP nguồn).

## P2 — Thiếu số liệu / chi tiết, cần bổ sung vào CSV và template

Những mục này thiết kế đã tự liệt kê ở “Câu hỏi cần chốt” — đúng,
chúng chặn việc viết trigger thật, không chặn việc dựng nền GĐA:

1. **Ngưỡng vận hành:** công suất ra TWTA bình thường, công
   suất phản xạ tối đa, MER tối thiểu, bitrate tối thiểu từng
   kênh, nhiệt độ tối đa từng loại thiết bị. Không có số này
   thì trigger chỉ là khung rỗng.
2. **Danh sách cặp 1+1 / 4+1 và bên nào đang là chính**
   (TWTA, Mux, điều chế, C-band 4+1). Trigger Disaster
   “cả hai bên cùng lỗi” cần biết chính xác hai host nào là
   một cặp — tag `pair` trong CSV phải điền đủ, không để trống.
3. **Danh mục IP đầy đủ:** các ô “KTCN điền” còn rất nhiều
   (Mux, NMX, CA, PSI/SI, NAS, NTP, switch, upconverter,
   TWTA, ACU, thiết bị C-band). Switch “Cisco .99” còn thiếu
   cả 3 octet đầu. Chưa có CSV đầy đủ thì `provision.py`
   chưa chạy được.
4. **Cổng dịch vụ:** cổng ECMG/EMMG của từng hệ CA
   (Irdeto/ViCAS/Sumavision khác nhau), cổng/tên dịch vụ NMX,
   cổng quản trị của từng loại điều chế. Kiểm tra cổng mà
   không biết số cổng thì không viết được item.
5. **MIB còn thiếu:** Electra X2, Tandberg SM-6620, UT-4514,
   TWTA CPI, Bridge Technologies 5.3. Trong lúc chờ, làm
   template từ `snmpwalk` như thiết kế đã nêu — nhưng phải
   ghi lại OID đã walk được vào repo, đừng để OID chỉ nằm
   trong đầu người làm.
6. **Radyne-MIB cho DM240-XR:** “cần thử” là đúng. DM240XR
   có thể không dùng đúng MIB này; bước đầu GĐD phải là
   `snmpwalk` thử trên một máy dự phòng, rồi mới viết template.
7. **Người nhận leo thang:** chưa có tên người nhận khi
   Disaster 20 phút không ai Ack. Action leo thang không
   viết được nếu thiếu chat ID / user ID này.
8. **Bản đồ chuỗi phát sóng:** trong bản đồ có Router SDI/ASI
   và nguồn quang VNPT/FPT/Viettel, nhưng các nút này không
   có trong bảng danh mục thiết bị. Quyết định: đưa vào
   inventory (dù chỉ ping) hay vẽ dạng nút ngoài không giám sát.
9. **Dịch vụ thử THU NGHIEM:** GĐC yêu cầu tắt dịch vụ thử
   trong Mux để kiểm tra Disaster mất kênh. Cần ghi rõ dịch
   vụ này do ai tạo, ở Mux nào, và lịch tắt thử — đừng để
   lúc nghiệm thu mới đi tìm.
10. **Múi giờ / NTP:** probe đã chỉnh tay về đúng giờ, nhưng
    chưa cấu hình NTP về hệ thống đồng bộ thời gian của Headend.
    Làm việc này **trước GĐC**, nếu không timestamp của probe,
    Zabbix và hệ thống log lệch nhau và không đối chiếu được
    sự kiện.
11. **LLD từ `alarms` XML:** alarms là danh sách tạm thời —
    cảnh báo bật/tắt liên tục. LLD theo alarms sẽ tạo/xóa item
    liên tục. Nên LLD theo danh sách luồng/dịch vụ ổn định
    (`status`/`pidinfo`), còn `alarms` chỉ dùng làm nguồn
    trigger/đếm, không dùng làm nguồn discovery.
12. **Multicast của probe:** cổng Data `10.10.20.59` đang
    0 kbps, chưa join multicast nào từ Mux. `ethdata`/`mwdata`
    sẽ trống cho tới khi join. Ghi bước join multicast vào
    checklist GĐC.
13. **Chi tiết nhỏ:** trong file gốc có dòng “Muse mở tab Data
    kiểm tra định dạng trước khi chọn cách” — đây là ghi chú
    việc, nên chuyển thành checklist GĐC, không để trong
    thiết kế chính thức. Caption kiến trúc bị lặp 2 lần trong
    file xuất — chỉ là lỗi trình bày khi xuất file, không
    ảnh hưởng nội dung. README của repo ghi “Zabrix” — sửa
    thành “Zabbix”.

## Lộ trình — đề xuất điều chỉnh

| Giai đoạn | Đánh giá |
|---|---|
| GĐA — Dựng nền (tuần 1) | Làm được ngay sau khi sửa P0-4, P0-5, P0-6, P0-7 (P0-1 đã chốt đúng ngày 23/12). Thêm vào GĐA: bảng ước tính NVPS, cặp phiên bản Zabbix/TimescaleDB, cấu hình proxy buffer, dead-man switch tối thiểu (P1-1). |
| GĐB — Headend (tuần 2–3) | Làm được. Lưu ý P0-3 (agent 1 cho Server 2012) và P0-2 (cửa sổ trigger theo mức). |
| GĐC — Probe Bridge (tuần 3–4) | Làm được, nhưng dọn probe + NTP + mẫu XML phải xong **trước** khi viết template, không làm song song. LLD theo `status`/`pidinfo`, không theo `alarms`. |
| GĐD — Uplink Hà Nội (tuần 4–7) | Tách serial ra khỏi đường găng (P1-4). Phần SNMP làm trước, nghiệm thu Hà Nội không chờ serial. |
| Trạm Khánh Hòa (proxy) | Để phase cuối như đã chốt là đúng, nhưng cấu hình buffer (P0-6) phải viết từ lúc làm `docker-compose.proxy.yml`, đừng để tới lúc lắp trạm mới nghĩ tới. |
| GĐE — Tinh chỉnh, nghiệm thu (tuần 7–9) | Thêm: kiểm tra khôi phục từ `pg_dump` thật, kiểm tra dead-man switch, kiểm tra trap-shipper đếm đủ 2 đầu. Ngưỡng sau 2 tuần chạy thật là đúng — đừng chốt ngưỡng từ đầu rồi không sửa lại. |

Lịch các giai đoạn trong file gốc xếp chồng nhau (GĐB tuần 2–3,
GĐC tuần 3–4, GĐD tuần 4–7) trong khi chỉ có một người làm.
Đọc thành lịch tuần tự thì tổng đã là 9 tuần chưa tính serial
và Khánh Hòa; nên chốt lại lịch theo tuần tự, hoặc ghi rõ
phần nào làm song song được với phần nào.

## Checklist chốt trước GĐA (đưa cho KTCN / anh Dũng)

- [x] Xác nhận dải IP: đúng là `192.169.30.x` (user chốt 23/12/2026, P0-1 đã đóng).
- [ ] Cấu hình thật máy zbx-hn-01 (CPU/RAM/ổ) để chia tài nguyên
      với máy log.
- [ ] Cặp phiên bản Zabbix 7.0.x + TimescaleDB + PostgreSQL 16 (P0-4).
- [ ] Danh mục IP đầy đủ, thay các ô “KTCN điền”; danh sách cặp
      1+1 và bên đang là chính; người nhận leo thang Disaster.
- [ ] Ngưỡng vận hành: TWTA, MER, bitrate từng kênh, nhiệt độ.
- [ ] MIB Electra X2 / SM-6620 / UT-4514 / TWTA CPI / Bridge 5.3,
      hoặc lịch `snmpwalk` trên thiết bị dự phòng.
- [ ] Thiết bị uplink có Ethernet kèm IP; upconverter/TWTA/ACU
      có Ethernet không hay chỉ serial; tài liệu giao thức M&C.
- [ ] Mẫu XML thật của probe: `status`, `alarms`, `etrdata`,
      `pidinfo`; luồng nào dùng thật, luồng nào tắt giám sát.
- [ ] Nhóm Telegram + chat ID + user ID người leo thang;
      bot Telegram riêng cho Zabbix.

## Nguồn kiểm chứng (Zabbix 7.0)

- Poller SNMP bất đồng bộ, `StartSNMPPollers`,
  `MaxConcurrentChecksPerPoller`, item `walk[]`/`get[]` chỉ
  dùng poller này còn OID kiểu cũ dùng poller đồng bộ:
  <https://www.zabbix.com/documentation/7.0/en/manual/introduction/whatsnew700>
- Yêu cầu phần mềm, PostgreSQL và TimescaleDB theo từng bản vá 7.0.x:
  <https://www.zabbix.com/documentation/7.0/en/manual/installation/requirements>
- Agent 2 yêu cầu tối thiểu Windows 10 / Server 2016
  (Go 1.21 trở đi), agent 1 hỗ trợ từ XP/2003:
  <https://www.zabbix.com/documentation/6.4/en/manual/installation/requirements>
- Proxy: `ProxyBufferMode`, `ProxyOfflineBuffer` (mặc định 1 giờ,
  phạm vi 1–720 giờ), `ProxyLocalBuffer`:
  <https://www.zabbix.com/documentation/7.0/en/manual/appendix/config/zabbix_proxy>

---
*File này là kết quả kiểm tra, không sửa tài liệu gốc.
Tài liệu gốc giữ nguyên tại `docs/nguon/`.*
