# bridges/

Cầu nối (script) chỉ viết khi SNMP/HTTP của thiết bị không đủ.

- `serial-mc/` — script đọc thiết bị chỉ có cổng nối tiếp
  (RS-232/485) qua bộ chuyển serial-IP (Moxa NPort hoặc tương
  đương). Làm sau cùng (GĐD-2), khi đã có tài liệu giao thức M&C
  của hãng. Chỉ đọc trạng thái, không gửi lệnh điều khiển.
- `bridge-probe/` — chỉ khi SNMP/HTTP của probe Bridge
  Technologies không đủ (dự phòng; thiết kế ưu tiên XML qua
  HTTP agent).

Chưa có file nào ở GĐA.
