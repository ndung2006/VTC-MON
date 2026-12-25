# templates/

Template Zabbix (YAML export) sẽ nằm ở đây, mỗi loại thiết bị
một file, tên bắt đầu bằng `VTC` — làm ở GĐB/GĐC, chưa có ở GĐA.

Quy tắc (P0-5, P0-7):

- Item SNMP mới BẮT BUỘC dùng cú pháp `walk[OID]` / `get[OID]`
  (đi qua SNMPPollers bất đồng bộ). Không dùng OID kiểu cũ.
- KHÔNG để giá trị community SNMP trong template. Community là
  secret macro `{$SNMP_COMMUNITY}` — chỉ tham chiếu, không điền
  giá trị vào file YAML.
- Ngưỡng luôn là macro (`{$ICMP_LOSS_WARN}`, `{$TEMP_MAX}`,
  `{$TS_BITRATE_MIN}`...) để chỉnh theo từng host mà không sửa
  template.
- Template cho Windows Server 2012 trở xuống: dùng agent 1 hoặc
  chỉ ping + cổng — agent 2 yêu cầu tối thiểu Windows 10 /
  Server 2016, không chạy được trên 2012 (P0-3).

Danh sách template sẽ viết (theo thiết kế gốc): VTC Base ICMP,
VTC Harmonic ProStream by SNMP,
VTC Harmonic Electra X2 by SNMP, VTC Comtech DM240 by SNMP,
VTC Uplink RF by script, VTC Windows legacy by ICMP+TCP,
VTC CA Server, VTC Bridge Probe. Template FortiGate / Cisco IOS /
Linux / Windows có sẵn trong Zabbix 7.0 thì dùng nguyên.

Đã xong (2026-12-24): `VTC Harmonic ProView 7100 by SNMP.yaml` —
v1 đã import thành công vào Zabbix 20:30 ngày 24/12/2026, 4 host
ProView đã chuyển sang template này. v2: 12 item tĩnh (thêm 3 item
trap SNMP_TRAP và 1 item severity DEPENDENT và 1 item reboot
DEPENDENT), LLD bảng cảnh báo `scCmnRaisedAlarmsTable` + bảng đích
trap + tuner C/N, Eb/No, Margin, trigger mất khóa đọc thẳng C/N = 0
(item CALCULATED cũ đã bỏ vì Not supported), ngưỡng margin 4 dB
(Average) và 2 dB (High), trigger theo mức cảnh báo của trap, 1 graph
ICMP, 1 dashboard trong template (`ProView 7100 overview`). Chỉ dùng
MIB nhánh chung Harmonic nên không có OID số cho BER, bitrate, nhiệt
độ, quạt (xem mô tả trong file template). Import bằng
`scripts/import-templates.py` (token `ZBX_API_TOKEN`, tạo trong
Zabbix UI). v2 đã import thành công 23:40 ngày 24/12/2026 sau 2 lần
lỗi (recovery_expression, key trap reboot); bản sửa lock đã import
lại 23:57 cùng ngày, trigger mất khóa đã nổ trên host .72 (tuner
289406979, C/N 0 dB). Chưa kiểm trap thật.

Đã xong (2026-12-25): `VTC Harmonic ProStream by SNMP.yaml` —
template cho Harmonic ProStream 9100 Mux/StatMux (cặp 1+1), làm từ
MIB `HARMONIC-PROSTREAM-MIB`, chưa import, chưa kiểm chứng trên
thiết bị thật (2 host chưa có IP — KTCN đang được hỏi). 28 item tĩnh
(7 chuẩn + 4 scalar MIB + 17 trap: catch-all `snmptrap[]`, 15 trap
đặt tên, 1 item severity DEPENDENT), LLD bảng trap client
(`prostreamAlarmClientTable`, 3 prototype), 22 trigger (3 tĩnh + 4
severity thang 1-7 + 15 trap đặt tên), 1 graph ICMP, 1 dashboard
trong template (`ProStream 9100 overview`), macro duy nhất
`{$ICMP_LOSS_WARN}` = 20. Phát hiện chính: MIB này không có OID poll
được cho vai trò Master/Slave, nhiệt độ, NTP hay CW — những thứ đó
chỉ tồn tại dưới dạng trap, nên template giám sát chúng bằng trap.
Cần kiểm live khi có IP: snmpwalk scalar + bảng client, gửi trap thử,
Master/Slave switch test, hGotNewConfiguration.

Đã xong (2026-12-25): `VTC Bridge Probe.yaml` —
template cho probe Bridge Technologies VB220 + VB272 (host probe-bridge-hn 192.168.20.59, phần mềm 5.3.0-9), làm từ file `full_config.xml` thật do Dũng tải từ Data > Eii > Full configuration. Master HTTP_AGENT GET XML Eii (URL `http://{HOST.IP}/probe?xml=1&exportMask=0x80000000&saveas=full_config.xml` ĐÃ XÁC NHẬN 2026-12-25, ghi rõ trong mô tả template), 9 item DEPENDENT đọc bằng XMLPATH, LLD dependent từ cùng XML (XML_TO_JSON + 7 macro JSONPath), 3 prototype theo stream, 1 trap catch-all `snmptrap[]`, 4 item hệ thống SNMP get, 4 trigger (fetch lỗi, không giám sát stream nào, SAT1 không có preset, SNMP không trả lời), 1 graph, 1 dashboard trong template (`Bridge Probe overview`), 4 macro ngưỡng SAT lấy từ preset Default (MER/SNR/EbNo 5 dB, signal -50 dBm, chờ KTCN chốt). Phát hiện chính: XML Eii chỉ là cấu hình, không có số đo live, 6 stream đều join false và monitorEtr false nên trigger "không giám sát stream nào" sẽ nổ ngay sau import, chờ KTCN xác nhận. Template KHÔNG có item ICMP (host đã có template ICMP Ping, trùng key sẽ lỗi). Đích trap 1 trên probe đã là 192.168.90.10, export mới 14:25 đã ghi đúng giá trị này (export 13:36 còn ghi 0.0.0.0), item đích trap chỉ để xem, không có trigger. Chưa kiểm live: HTTP auth, fetch từ 192.168.90.10 và từ trong container zbx-server, snmpget, import và gắn host, gửi trap thử.
