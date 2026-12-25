# CHANGELOG — VTC-MON

## Template Bridge Probe (2026-12-25)

- Template mới `VTC Bridge Probe.yaml` cho probe Bridge Technologies VB220 + VB272 (2 đầu vào RF DVB-S2), phần mềm 5.3.0-9, host probe-bridge-hn 192.168.20.59. Làm từ file `full_config.xml` thật do Dũng tải từ Data > Eii > Full configuration (88 KB, 900 lines, release 5.3.0-9, crc d11895ac), mọi XPath trong template đã chạy thử trên file này và trả đúng giá trị, mọi JSONPath LLD đã kiểm trên dạng JSON sau chuyển đổi XML sang JSON theo đúng quy tắc của Zabbix.
- Phát hiện quan trọng từ XML: file export Eii chỉ là CẤU HÌNH, không có số đo live. Không có alarm hiện tại, bitrate, trạng thái khóa sóng hay mức tín hiệu live trong XML. Template đọc trạng thái đã cấu hình: 6 kênh multicast (tất cả join false và monitorEtr false, port 5500, eth0), SAT1 có 1 preset TP1 10.968 GHz, SAT2 trống, ngưỡng SAT preset Default và vtc giống hệt nhau (SNR/MER/EbNo 5.00 dB, signal -50.0 dBm), 71 trường alarm toàn cục, 9 preset ETR. Giá trị live RF (MER, SNR, Eb/No, signal, bitrate) chưa có nguồn, 4 macro ngưỡng SAT chỉ để dành cho item RF live sau này, chưa item nào dùng.
- Item tĩnh 15: 1 master HTTP_AGENT GET XML Eii (delay 5m, history 1d vì XML 88 KB mỗi lần poll) + 9 item DEPENDENT đọc bằng XMLPATH từ master (số stream, số stream đã join, số stream giám sát ETR, số preset SAT1, số preset SAT2, số đích trap đã cấu hình, cờ NTP, release, CRC) + 1 item trap catch-all `snmptrap[]` + 4 item hệ thống SNMP get (uptime, name, descr, objectid, chờ snmpget kiểm chứng từ 192.168.90.10). LLD dependent trên master (XML_TO_JSON + 7 macro JSONPath dạng @attribute), 3 prototype (joined, monitorEtr, preset theo stream), không có trigger prototype. Macro 4 (ngưỡng SAT), valuemap 1 (join 0/1), dashboard 1 (`Bridge Probe overview`, 4 widget item), graph 1 (streams configured vs joined).
- URL export ĐÃ XÁC NHẬN 2026-12-25 14:19: master item dùng `http://{HOST.IP}/probe?xml=1&exportMask=0x80000000&saveas=full_config.xml`, đây là source URL từ chrome://downloads của file full_config.xml Dũng tải từ probe (exportMask 0x80000000 khớp mask trong XML). Ghi rõ CONFIRMED trong mô tả template, trong master item và trong kiểm tra verify. Web UI mở không cần đăng nhập nên master item không cấu hình HTTP auth.
- Kiểm lại với export mới 14:25 (crc 9495ef99, file `full_config__4.xml`): chỉ khác 2 dòng so với export 13:36 — crc và đích trap 1 đã là 192.168.90.10, khớp trang live, lệch đích trap đã hết. useTimeServer vẫn false trong XML mới (dropdown NTP trên UI chỉ là chế độ, không phải cờ bật). Mọi XPath khác giữ nguyên giá trị, verify vẫn 123 ĐẠT 0 LỖI.
- KHÔNG có item ICMP trong template: host probe-bridge-hn đã gắn template ICMP Ping, định nghĩa lại icmpping sẽ trùng key. Chuyện ICMP ngày 25/12: probe không trả ping lúc đầu vì gateway trên probe sai, Dũng sửa gateway lúc 13:42, fping từ trong container zbx-server tốt (0% loss, 0.628 ms), Zabbix UI 13:42 báo icmpping 1, loss 0%, 0.74 ms, problem Unavailable đã RESOLVED, không cần sửa compose. Master HTTP là health check của template, trigger nodata 10m.
- Sự thật live ghi trong mô tả template (ảnh Setup > Params 13:41): đích trap 1 đã là 192.168.90.10, community khớp macro chung, NTP 192.168.20.254 (nhưng useTimeServer false trong XML), múi giờ UTC+7, tên probe "1000 Probe", promiscuous ON, join multicasts ON (toàn cục, từng stream vẫn join false). Lệch đích trap đã hết: export mới 14:25 ghi đích 1 là 192.168.90.10, khớp trang live, item đích trap chỉ để xem, KHÔNG có trigger.
- Trigger 4, đều recovery_mode EXPRESSION, không recovery_expression: Eii fetch thất bại (nodata 10m, High), không giám sát stream nào (joined 0 trên 6 stream đã cấu hình, Warning, NỔ NGAY sau import theo thiết kế, chờ KTCN xác nhận probe có phải giám sát stream chưa), SAT1 không có preset (Warning), SNMP không trả lời (nodata sysUpTime 5m, High). Không trigger cho SAT2 (cố ý không dùng), ETR (lựa chọn cấu hình), đích trap (xem ở trên) hay CRC (chỉ để xem).
- Trap: chỉ catch-all vì không có MIB Bridge trong repo, chưa có trap đặt tên hay tách severity. Quan sát trap thật rồi mới thêm, kiểm xem nội dung trap ghi tên MIB hay OID số.
- `scripts/verify-zbx.py --only-local` — thêm hàm kiểm tra `check_template_bridge` (22 mục: tên, master HTTP, URL CONFIRMED, walk[]/get[], community macro, ngưỡng SAT macro, top-level, chuỗi, cú pháp biểu thức, lifetime, uuid, drawtype, không CALCULATED, không item ICMP, DEPENDENT + XMLPATH, LLD streams, XPath khớp XML thật bằng xml.etree, trap items, dashboard, recovery_mode, key audit, graph). Kết quả 123 ĐẠT 0 LỖI 1 CẢNH BÁO (cảnh báo TLS trap-shipper đã biết).
- Chưa làm: HTTP auth cho URL Eii, fetch XML bằng HTTP từ 192.168.90.10 và từ trong container zbx-server, snmpget 4 item hệ thống, import template rồi gắn cho probe-bridge-hn cạnh template ICMP Ping, kiểm tra LLD ra đủ 6 stream, gửi trap thử và xem catch-all nhận được, KTCN xác nhận probe có phải giám sát stream không và chốt ngưỡng vận hành thay giá trị SAT ban đầu.

## Template ProStream 9100 (2026-12-25)

- Template mới `VTC Harmonic ProStream by SNMP.yaml` cho Harmonic ProStream 9100 Mux/StatMux (cặp 1+1: mux-prostream-9100-main và mux-prostream-9100-backup, cùng dùng template này, chưa có IP — KTCN đang được hỏi). Làm từ MIB `HARMONIC-PROSTREAM-MIB` (nhánh prostream 1.3.6.1.4.1.1563.1), chưa kiểm chứng trên thiết bị thật.
- Phát hiện quan trọng từ MIB: MIB này chỉ định nghĩa 4 scalar poll được (platformSerialNumber, prostreamAlarmVersion, prostreamLastAlarmID, prostreamLastAlarmTime) + 1 bảng trap client + 6 varbind của trap. KHÔNG có OID poll được cho vai trò Master/Slave, nhiệt độ, NTP hay CW — những thứ đó chỉ tồn tại dưới dạng trap (365 trap type). Vì vậy template này giám sát vai trò/phần cứng/nhiệt độ/NTP/CW bằng trap, không phải bằng polling; thiết bị im lặng trông vẫn khỏe cho tới khi gửi trap, chỉ có last alarm ID/time làm dấu hiệu heartbeat.
- Item tĩnh 28: 7 item chuẩn như ProView (uptime, name, descr, objectid, ping/loss/response) + 4 scalar MIB + 17 trap (catch-all `snmptrap[]`, 15 trap đặt tên, 1 item severity DEPENDENT tách trapSeverity bằng REGEX) + 1 discovery rule bảng trap client (3 prototype: IP, replay mode, status). Macro duy nhất `{$ICMP_LOSS_WARN}` = 20. Thang severity của MIB này là 1-7 (inform, notice, warning, error, critical, alert, emergency), khác thang 0/4/5/6 của ProView — valuemap riêng, 4 trigger severity (Disaster khi >= 6, High khi = 5, Average khi = 4, Warning khi = 3, recovery nodata 10m).
- 15 trap đặt tên theo tài liệu thiết kế: Master OFF, Slave ON, 4 trap redundancy (primary inactive, backup active, no backup, no primary), NTP failure, CW failure, no CWS active, CWS failed, SCS ECMG connection failure, CPC temp, CPC voltage, CPC HW failure, new configuration. Mỗi trap có trigger riêng dạng `length(last(snmptrap["..."]))>0` + recovery nodata 10m — trigger tham chiếu trực tiếp key snmptrap có dấu nháy, dạng này dùng trong trigger expression của Zabbix (ví dụ snmptrap["linkDown"] trong tài liệu và diễn đàn). Một trap đặt tên nổ cả trigger riêng lẫn trigger severity — 2 problem cho 1 sự kiện, ghi rõ trong mô tả template là cố ý.
- KHÔNG có item CALCULATED: bài học 24/12/2026 (item calculated proview.tuner.locked bị Not supported vì Zabbix không đổi tên template trong công thức thành tên host). Mọi giá trị suy ra đều là trigger đọc thẳng trên item nguồn.
- Regex severity đã thử với 5 mẫu trap dựng từ MIB (tên MIB + OID số, INTEGER: 5 + INTEGER: critical(5), emergency(7), warning(3)) và 1 mẫu âm (trap không có trapSeverity) — đều đúng; kiểm tra này nằm trong `verify-zbx.py` để chạy lại mỗi lần.
- `scripts/verify-zbx.py --only-local` — thêm hàm kiểm tra `check_template_prostream` (20 mục: tên, walk[]/get[], community macro, ngưỡng macro, top-level, chuỗi, cú pháp biểu thức, lifetime, uuid, drawtype, không CALCULATED, 4 scalar, LLD trap client, trap items, severity 1-7, regex severity, 15 trigger trap, dashboard, recovery_mode, key audit). Kết quả 101 ĐẠT 0 LỖI 1 CẢNH BÁO (cảnh báo TLS trap-shipper đã biết).
- Chưa làm: KTCN cung cấp IP 2 host → snmpwalk scalar + bảng client từ 192.168.90.10, gửi trap thử, kiểm tra Master/Slave switch test (fail main sang backup, xác nhận Master OFF trên main + Slave ON/backup active trên backup), đổi cấu hình để kiểm hGotNewConfiguration; sau đó import bằng `scripts/import-templates.py` (token `ZBX_API_TOKEN`) hoặc import tay trong Zabbix UI, rồi gắn template cho 2 host.

## Template ProView 7100 v2 (2026-12-24)

- Ngưỡng margin theo tài liệu thiết kế: thêm macro `{$TUNER_MARGIN_WARN}` = 4 dB (Average), đổi `{$TUNER_MARGIN_MIN}` từ 0 thành 2 dB (High). Trigger margin cũ (uuid e832839c) được tái dùng cho mức critically low vì import với deleteMissing=false không xóa trigger cũ trên server.
- Trạng thái khóa sóng theo tuner: thêm item prototype CALCULATED `proview.tuner.locked[{#SNMPINDEX}]` (1 khi C/N trên 0, ngược lại 0) và trigger prototype High mất khóa sóng. Đây là SUY LUẬN, không phải số đo trực tiếp: giả định tuner chỉ báo C/N khi đã khóa và báo 0 khi idle hoặc mất khóa, tuner idle không được discovery vì filter chỉ giữ C/N khác 0. Cần KTCN xác nhận giả định này.
- Trap items: thêm 3 item SNMP_TRAP (`snmptrap["scCmnAlarmOn"]`, `snmptrap["scCmnAlarmOff"]`, `snmptrap["scCmnGoingToReboot"]`) và 1 item DEPENDENT `proview.trap.alarm.severity` tách mức cảnh báo khỏi nội dung trap bằng REGEX. Thêm 3 trigger theo mức cảnh báo (6 Disaster, 5 High, 4 Warning, recovery bằng nodata 10m) và 1 trigger reboot High (dùng hàm `length()` của Zabbix 7.0, không phải `strlen()` cũ). Item severity là DEPENDENT (master là item trap) để trigger tham chiếu được bằng key riêng, hai item trap chung một key sẽ không tham chiếu được.
- Đường trap tới server đã nối sẵn: `ZBX_ENABLE_SNMP_TRAPS` = true trên zabbix-server, volume chia sẻ `zbx-snmptraps` giữa container snmptraps và server, file `snmptraps.log` là nơi Vector đọc để gửi bản sang syslog-ng. Item trap sẽ có dữ liệu ngay khi trap đầu tiên tới, không cần nối thêm gì.
- Template dashboard mới `ProView 7100 overview`: 3 widget item (System name, System uptime, ICMP response time) và 1 widget graphprototype cho graph tuner theo từng tuner. Đây là dashboard theo template, không thay dashboard 401 đã tạo tay trên UI.
- Sửa OID trap trong mô tả template theo MIB: nhánh đúng là `1.3.6.1.4.1.1563.4466.1.1.1.1.1.4.1.25` (scCmnAlarmOn .3, scCmnAlarmOff .4, scCmnGoingToReboot .1), mô tả v1 ghi sai thành `1.3.6.1.4.1.1563.4466.1.1.2.3`.
- Regex severity viết theo đúng định dạng trap của script `zabbix_trap_handler.sh` trong image `zabbix-snmptraps` (dòng varbind dạng `OID = TYPE: VALUE`), chấp nhận cả dạng tên MIB và dạng OID số của varbind severity, cả `INTEGER: 6` và `INTEGER: critical(6)`. Chưa kiểm bằng trap thật: tiêu chí nghiệm thu GĐB là rút tín hiệu RF trên ProView dự phòng rồi xem trap scCmnAlarmOn có tới và trigger severity có nổ không. Trap item khớp theo TÊN nên cần snmptrapd trong container snmptraps giải được tên MIB HVN từ `./mibs`, nếu nội dung trap chỉ có OID số thì đổi key item sang OID số trong mô tả template.
- Script mới `scripts/import-templates.py`: import mọi file `*.yaml` trong `templates/` lên Zabbix qua API `configuration.import` (rules createMissing + updateExisting, deleteMissing false), token lấy từ biến môi trường `ZBX_API_TOKEN`, không hardcode, không ghi token vào file hay log. Token tạo trong Zabbix UI (Administration -> General -> API tokens), quyền tối thiểu, có hạn, 1 token cho 1 script. Có `--dry-run`, `--file`, `--yes`, mặc định hỏi xác nhận trước khi gọi API.
- `scripts/verify-zbx.py --only-local` — thêm 7 kiểm tra cho v2 (ngưỡng margin 4/2, lock calculated + trigger, trap items + severity triggers + recovery nodata, dashboard trong template, OID trap đúng theo MIB, recovery_mode của trigger có recovery_expression, key trong trigger expression đều tồn tại) và cập nhật kiểm tra cú pháp biểu thức từ 8 lên 14 biểu thức. Kết quả 81 ĐẠT 0 LỖI 1 CẢNH BÁO (cảnh báo TLS trap-shipper đã biết).
- Sửa lỗi import v2 lần 2 (23:38 ngày 24/12/2026): `Import failed — Incorrect item key "proview.trap.reboot" provided for trigger expression` — trigger reboot tham chiếu key `proview.trap.reboot` nhưng file không có item nào mang key đó (item trap thật dùng key `snmptrap["scCmnGoingToReboot"]`). Đã thêm item DEPENDENT `proview.trap.reboot` (master là item trap reboot, cùng mẫu với item severity), và sửa 4 chỗ văn bản ghi nhầm key `proview.trap.alarm.on` (mô tả item severity + opdata của 3 trigger severity) thành key trap thật. Thêm 1 kiểm tra vào `verify-zbx.py`: mọi key mà expression và recovery_expression tham chiếu (trigger tĩnh + prototype) phải tồn tại trong file dưới dạng item hoặc item prototype — kiểm tra này rà toàn bộ file, không chỉ lỗi vừa gặp.
- Bỏ item calculated khóa sóng (24/12/2026, sau khi import v2 thành công): 5 item `proview.tuner.locked` trên 3 host đều Not supported, lỗi `Cannot evaluate function: item "/VTC Harmonic ProView 7100 by SNMP/proview.tuner.cn[...]" does not exist` — Zabbix không đổi tên template trong công thức calculated thành tên host nên công thức trỏ tới item không tồn tại. Đã bỏ item calculated, trigger mất khóa đọc thẳng `last(.../proview.tuner.cn[{#SNMPINDEX}])=0` (cùng mẫu với trigger C/N thấp và margin, giữ tên và mức High). Số item tĩnh vẫn 12, item prototype còn 10. Import lại cần bật Delete missing để xóa 5 item lock cũ trên host. Lưu ý: tuner [289406979] của host .72 đang đọc C/N 0 dB lúc 23:51 ngày 24/12/2026 nên trigger mất khóa mới sẽ nổ ngay sau khi import — đúng như thiết kế suy luận, chờ KTCN xác nhận tuner này mất tín hiệu thật hay chỉ idle.
- Sửa lỗi import v2 (23:36 ngày 24/12/2026): `Import failed — Incorrect value for field "recovery_expression": should be empty` — Zabbix 7.0 chỉ cho `recovery_expression` khi `recovery_mode` là `RECOVERY_EXPRESSION`, còn 4 trigger (3 severity trap + reboot) đang để `recovery_mode` EXPRESSION kèm `recovery_expression` nodata 10m, nên import bị hủy toàn bộ (template trên server không đổi). Đã đổi `recovery_mode` của đúng 4 trigger đó thành `RECOVERY_EXPRESSION` (đối chiếu `C70XmlValidator.php` nhánh release/7.0), các trigger khác giữ EXPRESSION. Thêm 1 kiểm tra recovery_mode vào `verify-zbx.py`.
- Kiểm thêm bằng script một lần với mã nguồn validator 7.0 (`C70XmlValidator.php`): mọi key trong file đều nằm trong tập cho phép theo từng ngữ cảnh (template, top-level, discovery rule, item, trigger, graph, graph item, dashboard, widget, field), mọi giá trị đều là chuỗi. Regex severity đã thử với 4 dạng trap mẫu (tên MIB + OID số, `INTEGER: 6` + `INTEGER: critical(6)`) và đều tách đúng mức cảnh báo, trap reboot không khớp nhầm.
- Chưa làm: tạo token API trong Zabbix UI rồi chạy `scripts/import-templates.py`, import bản v2 vào Zabbix, kiểm trap thật bằng tiêu chí nghiệm thu GĐB.

## Template ProView 7100 (2026-12-24)

- Sửa format export cho đúng Zabbix 7.0 sau khi import lần đầu lỗi `Import failed — Invalid tag "/zabbix_export/templates/template(1)": unexpected tag "triggers"`. Đối chiếu mã nguồn validator 7.0 (`C70XmlValidator.php`): template không có tag `triggers`/`graphs`, 2 tag này là phần tử top-level của `zabbix_export`, nên đã chuyển 3 trigger tĩnh và 1 graph lên top-level, biểu thức trigger đã dùng sẵn dạng đầy đủ `{Template:item.func()}` nên giữ nguyên. Sửa thêm `ymin_type`/`ymax_type` trong graph thành `ymin_type_1`/`ymax_type_1` theo đúng schema 7.0. Thêm 1 kiểm tra vào `verify-zbx.py` (triggers/graphs phải ở top-level, không lồng trong template).
- Thêm chỉ số tuner C/N, Eb/No, Margin vào template (discovery rule `proview.tuners.discovery` trên bảng `scCmnPorts`): cột .5 là Eb/No x100, cột .6 là margin x100, cột .9 là C/N x100, mỗi tuner một hàng (index 289406977-980 = tuner 1-4), giá trị chia 100 ở preprocessing, chỉ phát hiện tuner có C/N khác 0. Mapping đối chiếu số live trên web UI ProView ngày 24/12/2026: .72 tuner1 C/N 15.27 / Eb/No 11.79 / margin 7.36 khớp web UI 15.29 / 11.80 / 7.38; .83 tuner1 và tuner3 cùng 17.43 / 14.04 / 9.52. Kèm 3 item prototype, 2 trigger prototype (C/N thấp dưới `{$TUNER_CN_MIN}` = 10 dB, margin thấp dưới `{$TUNER_MARGIN_MIN}` = 0 dB, ngưỡng ban đầu chờ KTCN chốt) và 1 graph prototype theo tuner. Thêm 1 kiểm tra tuner vào `verify-zbx.py`.
- Sửa lỗi import lần 2 (19:51 ngày 24/12/2026): `Invalid tag ".../graph_prototypes/graph_prototype(1)/width": a character string is expected` — Zabbix 7.0 bắt mọi giá trị trong file export là chuỗi, số không nháy (`width: 900`) hay `true`/`false` trần đều lỗi. Đã bỏ hết trường graph có giá trị bằng mặc định của Zabbix (graph và graph prototype chỉ còn uuid + name + graph_items), `sortorder` thêm dấu nháy. Thêm 1 kiểm tra vào `verify-zbx.py` (không còn số hay boolean trần trong file).
- Sửa lỗi import lần 3 (19:56 ngày 24/12/2026): `Invalid tag ".../graph_items/graph_item(1)/drawtype": unexpected constant "LINE"` — kiểu đường vẽ phải là `SINGLE_LINE` (đường thường), không phải `LINE`. Đã sửa 4 chỗ (1 graph + 3 graph prototype), rà toàn bộ giá trị dạng hằng trong file đối chiếu `CXmlConstantName.php` của Zabbix 7.0: chỉ còn `LINE` là sai, còn lại đều đúng. Thêm 1 kiểm tra drawtype vào `verify-zbx.py`.
- Sửa lỗi import lần 4 (20:00 ngày 24/12/2026): `Invalid parameter "/1/uuid": must be 32 characters long` — UUID trong file export Zabbix 7.0 phải là 32 ký tự hex không gạch nối, còn file đang dùng dạng uuid4 có gạch nối (36 ký tự). Đã bỏ gạch nối ở cả 33 uuid (vẫn duy nhất). Thêm 1 kiểm tra định dạng uuid vào `verify-zbx.py`.
- Sửa lỗi import lần 5 (20:06 ngày 24/12/2026): `Invalid parameter "/1/lifetime": value must be one of 0, 3600-788400000` — lifetime của discovery rule đổi ra giây phải từ 1 giờ trở lên, còn `30m` chỉ bằng 1800 giây. Đã đổi lifetime của rule alarm và rule tuner từ `30m` sang `1h` (rule trapdest giữ `30d`). Thêm 1 kiểm tra lifetime vào `verify-zbx.py`.
- Sửa lỗi import lần 6 (20:26 ngày 24/12/2026): `Invalid parameter "/1/expression": incorrect expression starting from "{VTC Harmonic ProView 7100 by SNMP:proview.alarm.severity[{#SNMPINDEX}].last()}=6"` — Zabbix 7.0 bắt biểu thức trigger dùng cú pháp hàm mới (`last(/HOST/KEY)`, `avg(/HOST/KEY,5m)`), không nhận cú pháp cũ `{HOST:KEY.last()}`. Đã đổi cả 8 biểu thức (3 tĩnh + 5 prototype), đối chiếu template chính thức Dell iDRAC by SNMP của Zabbix 7.0. Thêm 1 kiểm tra cú pháp biểu thức vào `verify-zbx.py`.
- `templates/VTC Harmonic ProView 7100 by SNMP.yaml` — template đầu tiên của GĐB, làm từ file MIB Dũng gửi (`harmonic-mibs-proview-prostream.zip`, 7 file HVN-* + `Prostream.mib`), giải cây OID bằng parser tự viết vì máy này không có `snmptranslate`.
- File MIB giải ra 171 OID, 0 OID chưa giải được, gốc Harmonic `1.3.6.1.4.1.1563.4466.1.1`.
- Template gồm 7 item tĩnh (ICMP ping/loss/response time, sysUpTime, sysName, sysDescr, sysObjectID), 2 discovery rule (bảng cảnh báo đang có `scCmnRaisedAlarmsTable` và bảng đích trap `scTrapDestTable`), 3 trigger tĩnh (mất ping, mất gói ICMP cao, SNMP không trả lời) và 3 trigger prototype theo mức cảnh báo (critical Disaster, major High, warning Warning), 1 graph (ICMP response time), 1 macro (`{$ICMP_LOSS_WARN}` = 20) và 1 valuemap mức cảnh báo (0 Normal, 4 Warning, 5 Major, 6 Critical).
- Mọi item SNMP dùng cú pháp `get[]` hoặc `discovery[]`, không có OID kiểu cũ, community chỉ là tham chiếu macro `{$SNMP_COMMUNITY}`, không có giá trị thật trong file.
- Giới hạn đã biết, ghi trong mô tả template: bộ MIB gửi kèm chỉ có nhánh chung Harmonic, không có MIB riêng của ProView nên không có OID số cho khóa sóng, C/N, BER, bitrate đầu ra, nhiệt độ hay quạt, các lỗi đó chỉ hiện gián tiếp qua bảng cảnh báo (mã lỗi 2 mất đồng bộ, 40 BER cao, 41 Eb/N0 thấp, 85 không thấy sóng mang, 86 lỗi giải điều chế, 107 lỗi đầu vào) và qua trap `scCmnAlarmOn`/`scCmnAlarmOff`/`scCmnGoingToReboot`.
- File MIB của hãng đã giải vào `mibs/` dạng phẳng (8 file), `.gitignore` chặn commit nên `git status` không hiện file `.mib` nào.
- `scripts/verify-zbx.py --only-local` — thêm 5 kiểm tra template ProView (tên template, chỉ dùng `walk[]`/`get[]`/`discovery[]`, community là macro, có LLD bảng cảnh báo, ngưỡng là macro), kết quả 67 ĐẠT 0 LỖI 1 CẢNH BÁO (cảnh báo TLS trap-shipper đã biết).
- Chưa làm: push file lên repo, import template vào Zabbix, chuyển 4 host ProView HN từ template ICMP Ping sang template này + interface SNMP.

## Cổng web 8386 (2026-12-24)

Chưa deploy lên máy thật nào. Docker không có sẵn trên máy làm việc này nên `docker compose config` chưa chạy được ở đây. Chạy `verify-zbx.py` đầy đủ và `docker compose config` trên máy deploy trước khi coi gói này là xong.

### Thêm mới

- Cổng web khó đoán 8386 cho service `zabbix-web`, Coolify route domain `mon.vtctech.xyz` tới internal port 8386.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra cổng 8386 và kiểm tra không còn mount file nào cho web.
- `docs/huong-dan-cai-dat-coolify.md` và `README.md` — internal port của domain là 8386.

### Sửa lỗi proxy không tới được web (2026-12-24)

- Sau Redeploy thành công commit `44f3ab8`, web trong container nghe 8386 và trả 200, nhưng Traefik trả `mon.vtctech.xyz` 503 trong khi `tsht.vtctech.xyz` vẫn 200, hai route tunnel giống hệt nhau nên tunnel không phải nguyên nhân.
- Nguyên nhân: `zbx-web` chỉ ở hai mạng `vtc-zabbix_zbx-backend` và `vtc-zabbix_zbx-front`, không chung mạng nào với `coolify-proxy`, mà proxy chỉ gọi được container chung mạng với nó, chế độ Raw lại không tự gắn mạng.
- Cách sửa: `zabbix-web` trong bản Coolify nối thêm mạng `coolify` dạng external, các service khác giữ nguyên.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra web nối mạng coolify.

### Sửa lỗi web nối nhầm Postgres của Coolify (2026-12-24)

- Sau Redeploy thành công commit `a6b8c26`, web đã vào mạng coolify nhưng kẹt vòng lặp mỗi 5 giây, báo sai mật khẩu user `zabbix` khi nối tới `postgres` ở địa chỉ IPv6 `fd0a:3f95:e15c::3`, nginx không khởi động được nên mon vẫn 503.
- Nguyên nhân: trên mạng coolify, Postgres của chính Coolify (container `coolify-db`) cũng có service tên `postgres`, nên DNS trong web phân giải `postgres` ra địa chỉ của `coolify-db` thay vì Postgres của VTC-MON, kiểm chứng bằng `getent hosts postgres` trong web ra IPv6 của `coolify-db`, trong server ra `10.0.13.3` là Postgres của VTC-MON.
- Cách sửa: `zabbix-web` trong bản Coolify đặt `DB_SERVER_HOST` là `zbx-postgres`, tên container này chỉ có trên mạng `zbx-backend` nên không đụng tên nào khác, server không nối mạng coolify nên vẫn dùng `postgres` bình thường.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra web nối DB bằng tên `zbx-postgres`.

### Sửa lỗi Traefik không có route cho mon (2026-12-24)

- Sau Redeploy thành công commit `5bc594e`, web hết vòng lặp DB, PHP-FPM ready, gọi thẳng từ proxy tới web bằng tên đã trả về trang Zabbix, nhưng Traefik vẫn trả mon 503.
- Nguyên nhân: ở chế độ Raw, Coolify deploy file y nguyên và KHÔNG tự gắn nhãn Traefik cho service, kiểm chứng bằng `docker inspect zbx-web` không có nhãn `traefik.*` nào trong khi app vtcsi chạy tốt trên cùng máy có đủ nhãn, và không file nào trong `/data/coolify/proxy/dynamic/` nhắc tới `mon.vtctech.xyz`, nên Traefik không biết route nào tới web và domain rơi về trang 503 mặc định.
- Cách sửa: ghi nhãn Traefik trực tiếp vào `zabbix-web` trong bản Coolify, mẫu chép theo app vtcsi, router `vtc-mon` cho domain `mon.vtctech.xyz`, cổng 8386, mạng `coolify`, chứng chỉ letsencrypt.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra web có nhãn Traefik cho mon.

### Logo và favicon riêng cho web (2026-12-24)

- Dũng gửi 2 file SVG: logo rộng 960x280 và icon vuông 64x64, thay chữ ZABBIX trên trang đăng nhập và thanh bên.
- Cách làm: `zabbix-web/brand/` giữ 6 file, logo rộng có 2 cỡ hiển thị 228x66 cho trang đăng nhập và 182x53 cho thanh bên mở, icon vuông làm logo 24x24 khi thanh bên thu gọn, `favicon.ico` vẽ lại từ icon bằng PIL đủ 4 cỡ 16/32/48/64, `brand.conf.php` dùng cơ chế rebranding chính thức của Zabbix 7.0.
- Không mount file từ repo vì Coolify không copy file vào thư mục app trên host, entrypoint của `zabbix-web` trong cả hai file Compose tải file brand từ raw GitHub về `/usr/share/zabbix/local/conf/` và `favicon.ico` về thư mục gốc của web trước khi chạy entrypoint gốc.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra đủ file brand, `brand.conf.php` có đủ 3 khóa logo và entrypoint tải file brand.

### Sửa lỗi brand không áp dụng sau Redeploy (2026-12-24)

- Sau Redeploy thành công commit `56ef89b`, trang đăng nhập vẫn hiện logo ZABBIX đỏ mặc định, favicon vẫn là mặc định, kiểm chứng trong container thấy `/usr/share/zabbix/local/conf/` chỉ có file `.gitignore` của image, không có file brand nào, dù curl tay trong container tới raw GitHub trả 200.
- Nguyên nhân 1: `brand.conf.php` viết `$brand_conf = [...]`, tài liệu chính thức của Zabbix yêu cầu file này `return [...]`, gán biến sẽ bị bỏ qua âm thầm, đã sửa.
- Nguyên nhân 2: entrypoint tải file bằng vòng lặp `for f in ...`, Compose nội suy `$f` thành biến môi trường rỗng nên URL tải thành đường dẫn thư mục và curl `-f` lỗi âm thầm, đã sửa thành 6 lệnh curl riêng cho từng file, không dùng biến đô-la, lỗi nào cũng in `brand fetch failed` ra log container.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra `brand.conf.php` bắt đầu bằng `return [` và entrypoint không còn biến `$` chưa escape.

### Sửa lỗi brand vẫn không áp dụng vì container chạy UID 1997 (2026-12-24)

- Sau Redeploy thành công commit `61438b6`, log runtime của `zbx-web` cho thấy cả 6 file brand đều tải về được nhưng ghi ra đĩa lỗi `curl (23)`, kèm `brand fetch failed`, logo và favicon vẫn mặc định.
- Nguyên nhân: image Zabbix chạy mặc định bằng user zabbix (UID 1997, không phải root), thư mục `/usr/share/zabbix` không nằm trong danh sách chown của image nên entrypoint không ghi được file vào `local/conf` hay đè `favicon.ico`, kiểm chứng bằng Dockerfile chính thức của Zabbix.
- Cách sửa: thêm `user: root` cho `zabbix-web` trong cả hai file Compose, entrypoint gốc của image vẫn tự hạ quyền cho nginx và php-fpm.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra `zabbix-web` có `user: root`.

### Sửa lỗi mount file của Coolify (2026-12-24)

- Lần đầu làm cổng 8386 bằng cách mount file `./zabbix-web/nginx.conf` từ repo, Redeploy thất bại sau 1m35s vì Coolify không copy file từ repo vào thư mục app trên host mà chỉ tạo thư mục rỗng cho đường dẫn mount, Docker tạo `nginx.conf` thành thư mục và container `zbx-web` lỗi mount, không khởi động được.
- Kiểm chứng trên host: thư mục app `/data/coolify/applications/tqdkztmp180wpfzzoyzzrhug/` không phải bản clone đầy đủ của repo, không có `.git`, không có `docs/` hay `scripts/`, các thư mục `./ssl` và `./mibs` trống hoàn toàn dù trong repo có README.
- Cách sửa cho web: bỏ hẳn mount file, entrypoint của `zabbix-web` thêm `listen 8386` vào nginx.conf có sẵn trong image bằng sed rồi mới chạy entrypoint gốc, giữ nguyên `listen 8080` vì healthcheck có sẵn trong image gọi `http://localhost:8080/ping`, cổng 8443 HTTPS vẫn sống ở `nginx_ssl.conf` riêng, bản CLI vẫn dùng `443:8443` như cũ.
- File `zabbix-web/nginx.conf` trong repo đã xóa vì không còn mount nào dùng tới.
- Cùng lỗi mount file còn gặp ở `./trap-shipper/vector.toml`, trên host nó cũng bị tạo thành thư mục nên Vector không đọc được cấu hình từ lần deploy đầu, phải đặt file thật lên host bằng tay rồi Redeploy, xem mục mới trong hướng dẫn Coolify.
- Cổng UDP 162 đã kiểm chứng trên host: `docker-proxy` nghe trên `0.0.0.0:162`, trap vào được, lần `ss` trước không thấy chỉ vì container vừa tạo lại.

### Chưa xong

- Đặt file `vector.toml` thật lên host rồi Redeploy đã xong: Redeploy commit `44f3ab8` thành công 02m40s, cả 6 container Started, trap-shipper chạy tốt và đang chuyển trap, không còn lỗi Vector.
- Lỗi `no available server` trên `mon.vtctech.xyz` vẫn chưa sửa xong vì nguyên nhân thật là proxy không chung mạng với web, xem mục sửa lỗi proxy ngay trên đây, cần push bản này rồi Redeploy lại mới biết.

## Gói bảo mật (2026-12-24)

Chưa deploy lên máy thật nào. Docker không có sẵn trên máy làm việc này nên `docker compose config` chưa chạy được ở đây. Chạy `verify-zbx.py` đầy đủ và `docker compose config` trên máy deploy trước khi coi gói này là xong.

### Thêm mới

- `docs/bao-mat-vtc-mon.md` — tài liệu bảo mật theo đúng 4 yêu cầu user gửi tối 24/12/2026. Chặn `api_jsonrpc.php` từ Internet và chỉ cho phép từ mạng quản trị 10.0.9.0/24 và VPN. Giới hạn số lần thử đăng nhập trong web Zabbix và cân nhắc chỉ cho IP Việt Nam vào qua lớp geo ở Cloudflare hoặc FortiGate. Luôn cập nhật Zabbix lên bản vá mới nhất của dòng 7.0.x. Đưa nhật ký truy cập về Wazuh qua syslog-ng 192.168.90.10. Tài liệu viết theo chuẩn đã chốt: một tiêu đề `#` duy nhất, các mục là `##`, mỗi hướng dẫn là một bullet một ý, mọi lệnh nằm trong khối code riêng, không bảng, không dấu chấm phẩy, không gạch ngang dài.
- `trap-shipper/vector.toml` — thêm nguồn `web_logs` kiểu `docker_logs` chỉ đọc container `zbx-web` và gửi cùng sink syslog-ng với trap. Luồng trap giữ nguyên, không thay đổi.
- `docker-compose.yml` và `docker-compose.coolify.yml` — thêm mount Docker socket chỉ đọc cho service trap-shipper để nguồn `web_logs` đọc được nhật ký container zbx-web. Đây là thay đổi duy nhất trong hai file Compose của gói này. Image pin giữ nguyên 7.0.33, domain giữ nguyên mon.vtctech.xyz, SYSLOG_NG_HOST giữ nguyên 192.168.90.10.
- `scripts/verify-zbx.py --only-local` — thêm kiểm tra gói bảo mật: file bảo mật tồn tại và đủ 4 mục, một tiêu đề `#` duy nhất, không bảng, không dấu chấm phẩy, không gạch ngang dài, Vector có nguồn web_logs và sink nhận cả trap lẫn web, cả hai file Compose đều mount docker.sock chỉ đọc cho trap-shipper.
- `README.md` — thêm mục Bảo mật trỏ sang `docs/bao-mat-vtc-mon.md` và ghi rõ pin 7.0.33.
- `trap-shipper/README.md` — thêm mục Nhật ký web.

### Chưa làm bằng repo — làm tay sau deploy

- Quy tắc chặn api_jsonrpc.php và quy tắc geo chỉ cho IP Việt Nam vào làm tay trên giao diện Cloudflare và FortiGate. Cú pháp quy tắc cụ thể không ghi trong tài liệu vì chưa kiểm chứng được ở đây.
- Giới hạn số lần thử đăng nhập, vô hiệu guest, bật 2FA TOTP làm tay trong web Zabbix.
- Hai quy tắc cảnh báo Wazuh viết tay trên Wazuh manager thật và thử kích hoạt. Cú pháp quy tắc cụ thể không ghi trong tài liệu vì repo hiện không có mẫu quy tắc Wazuh nào để đối chiếu.
- Nguồn web_logs của Vector và đường nhật ký về Wazuh cần kiểm chứng trên máy thật sau deploy. Nhật ký nginx một mình không cho biết đăng nhập thành công hay thất bại nên quy tắc cảnh báo phải dùng thêm nguồn nhật ký kiểm tra của Zabbix.

## Bản Coolify (2026-12-23)

Chưa deploy lên máy thật nào; chỉ viết file local, chưa commit/push
là việc của bước sau. Docker không có sẵn trên máy làm việc này nên
`docker compose config` chưa chạy được ở đây — chạy
`verify-zbx.py` đầy đủ và `docker compose config` trên máy deploy
trước khi coi bản Coolify là xong.

### Thêm mới

- `docker-compose.coolify.yml` — bản Coolify của stack GĐA, dùng
  khi cài VTC-MON như 1 app mới trong Coolify v4.7.13 cạnh app
  `vtc-log-dev` (cùng server localhost, project VTCLOG /
  production). Bản CLI `docker-compose.yml` giữ nguyên, vẫn là
  bản chính. Khác biệt duy nhất so với bản CLI: (1) không dùng
  Docker secrets dạng file — mật khẩu DB bằng biến môi trường
  `POSTGRES_PASSWORD` (nhập trong Environment Variables của
  Coolify); (2) `zabbix-web` không publish 443:8443 — Coolify
  route domain tới internal port 8443 (cổng 443 đã bị proxy
  Coolify chiếm); (3) giữ nguyên publish 10051 và 162/udp.
  Image, poller/cache, healthcheck, giới hạn RAM/CPU, 3 mạng
  zbx-backend / zbx-front / zbx-lan giữ nguyên như bản CLI.
- `docs/huong-dan-cai-dat-coolify.md` — hướng dẫn từng bước
  trong giao diện Coolify: + New Resource → Application →
  GitHub repo `ndung2006/VTC-MON` branch `main` → Build Pack
  Docker Compose → Base Directory `/` → Docker Compose Location
  `/docker-compose.coolify.yml` → Compose deployment = Raw →
  Environment Variables (bảng đầy đủ, biến nào bắt buộc) →
  Domains cho `zabbix-web`, internal port 8443, Force HTTPS →
  Deploy → đăng nhập lần đầu → Telegram → provision GĐA →
  verify → test wan1 / rút cổng switch. Ghi rõ: không bật Auto
  Deploy vội; kiểm tra RAM/ổ trước; MIB/cert đưa lên host sau
  deploy (đường dẫn thư mục app đã clone phụ thuộc Coolify,
  kiểm tra bằng Terminal trước khi copy, đừng đoán).
- `scripts/verify-zbx.py --only-local`: thêm kiểm tra bản
  Coolify (parse YAML, không secrets file, không publish 443,
  vẫn ghim 7.0.33/2.30.0, vẫn có 10051 và 162/udp).
- `README.md`: thêm mục "Bản Coolify" trỏ sang file hướng dẫn
  và `docker-compose.coolify.yml`.

### Chưa chắc chắn — cần kiểm trên máy thật

- Đường dẫn thư mục repo đã clone của app Coolify trên host
  (để copy MIB/cert và tạo file `secrets/zabbix_api_token` cho
  `provision.py`): hướng dẫn ghi là kiểm tra bằng Terminal
  trước khi copy, chưa xác nhận đường dẫn cụ thể.
- Coolify có ghi đè `COMPOSE_PROJECT_NAME` / tên project Compose
  hay không: hướng dẫn ghi cứ để Coolify quyết, chưa kiểm chứng.
- `docker compose config` cho bản Coolify chưa chạy được ở đây
  (không có Docker) — phải chạy trên máy deploy.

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
