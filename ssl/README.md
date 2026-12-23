# ssl/

Chứng chỉ HTTPS cho web Zabbix (`zabbix-web`, cổng 443).

Đặt 2 file vào đây (cả hai đều bị `.gitignore` chặn, không commit):

- `ssl.crt` — chứng chỉ (nội bộ hoặc CA nội bộ)
- `ssl.key` — khóa riêng (chmod 600)

Nếu chưa có chứng chỉ, image web sẽ tự sinh chứng chỉ tự ký để
chạy thử — KHÔNG dùng chứng chỉ tự sinh đó cho vận hành thật.
