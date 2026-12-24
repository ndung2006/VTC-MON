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
ProView đã chuyển sang template này. v2: 11 item tĩnh (thêm 3 item
trap SNMP_TRAP và 1 item severity DEPENDENT), LLD bảng cảnh báo
`scCmnRaisedAlarmsTable` + bảng đích trap + tuner C/N, Eb/No, Margin,
khóa sóng suy ra từ C/N bằng item CALCULATED, ngưỡng margin 4 dB
(Average) và 2 dB (High), trigger theo mức cảnh báo của trap, 1 graph
ICMP, 1 dashboard trong template (`ProView 7100 overview`). Chỉ dùng
MIB nhánh chung Harmonic nên không có OID số cho BER, bitrate, nhiệt
độ, quạt (xem mô tả trong file template). Import bằng
`scripts/import-templates.py` (token `ZBX_API_TOKEN`, tạo trong
Zabbix UI). Chưa import bản v2 vào Zabbix, chưa kiểm trap thật.
