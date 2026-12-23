# mibs/

Đặt file MIB vào đây (thư mục này được mount read-only vào
`zabbix-server` và `zabbix-snmptraps` ở `/var/lib/zabbix/mibs`).
MIB của hãng KHÔNG commit vào git (bản quyền / chỉ dùng nội bộ)
— file MIB nào cũng bị `.gitignore` chặn, chỉ README này được track.

Cần có (theo thiết kế gốc):

| File | Dùng cho |
|---|---|
| `HVN-*.mib` (7 file, đã có trong `harmonic-mibs-proview-prostream.zip`) | ProView 7100 |
| `Prostream.mib` (đã có) | Mux ProStream 9100 |
| `Radyne-MIB.my` (đã có trong SMIDB, cần thử) | Điều chế Comtech DM240-XR |
| MIB Electra X2, Tandberg SM-6620, UT-4514, TWTA CPI, Bridge Technologies 5.3 | Chưa có — KTCN / anh Dũng bổ sung; trong lúc chờ, làm template từ kết quả `snmpwalk` và ghi OID vào repo |

Lưu ý: mọi file MIB phải nằm thẳng trong thư mục này, không để
trong thư mục con (Zabbix không đọc MIB trong thư mục con).
