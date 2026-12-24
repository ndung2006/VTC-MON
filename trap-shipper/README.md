# trap-shipper

Vector đọc `snmptraps.log` (volume chia sẻ với `zabbix-snmptraps`)
và gửi một bản sang syslog-ng của hệ thống log (Wazuh).

## Chống mất / trùng trap

- Checkpoint (vị trí đã đọc) lưu trong `./data/vector` — restart
  container thì đọc tiếp từ checkpoint, không đọc lại từ đầu.
- Nhận diện file bằng device + inode — file bị rotate thì Vector
  đọc tiếp file mới, không mất dòng đang đọc dở.
- Lần chạy đầu tiên chỉ đọc dòng mới (`read_from = "end"`).

## Nhật ký web

- Vector đọc nhật ký của container `zbx-web` bằng nguồn
  `docker_logs` (chỉ container này) qua Docker socket mount
  chỉ đọc, rồi gửi cùng sink syslog-ng với trap.
- Luồng trap giữ nguyên, không thay đổi.
- Cần kiểm chứng trên máy thật sau deploy: nhật ký web phải
  tới được syslog-ng rồi sang Wazuh, và nhật ký nginx một mình
  không cho biết đăng nhập thành công hay thất bại (xem
  `docs/bao-mat-vtc-mon.md`).

## Kiểm tra (GĐE)

Bắn một trap thử vào zbx-hn-01, rồi đếm ở cả hai đầu: Zabbix
nhận 1 (item `snmptrap.fallback` hoặc trap của host), syslog-ng
nhận 1, cùng IP nguồn của thiết bị gửi trap.

## TLS

Cấu hình giao kèm đang gửi TCP không mã hóa (để chạy được ngay
trong mạng quản trị ở GĐA). **Trước go-live phải bật TLS**: bỏ
comment khối `[sinks.syslog_ng.tls]` trong `vector.toml`, đưa CA
của syslog-ng vào `trap-shipper/ca.crt` (file này không commit),
và mount nó trong `docker-compose.yml`.
