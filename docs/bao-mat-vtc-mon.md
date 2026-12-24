# Bảo mật VTC-MON

- Tài liệu này gồm 4 yêu cầu bảo mật Dũng gửi tối 24/12/2026.

- Domain thật là mon.vtctech.xyz.

- Zabbix đang ghim bản 7.0.33.

- Hệ thống log là Wazuh và syslog-ng ở 192.168.90.10.

- Mọi bước làm tay trên giao diện đều ghi rõ là làm tay và cần kiểm chứng sau deploy.

- Không bước nào trong tài liệu này tự thay cho việc kiểm chứng trên hệ thật.

## Chặn đường dẫn API từ Internet

- Đường dẫn api_jsonrpc.php là chỗ dễ bị tấn công nhất vì đây là cửa duy nhất vào API Zabbix.

- Chỉ cho phép gọi api_jsonrpc.php từ mạng quản trị 10.0.9.0/24 và VPN.

- Chặn ở Cloudflare cho domain mon.vtctech.xyz bằng tay trên giao diện Cloudflare.

- Tạo quy tắc WAF trong Cloudflare khớp đường dẫn chứa api_jsonrpc.php và nguồn không thuộc mạng quản trị hoặc VPN rồi chặn yêu cầu đó.

- Không ghi cú pháp quy tắc Cloudflare cụ thể trong tài liệu này vì cú pháp và tên mục trong giao diện Cloudflare chưa kiểm chứng được ở đây.

- Chặn ở FortiGate bằng tay bằng cách từ chối truy cập trực tiếp từ Internet tới cổng 443 của zbx-hn-01.

- Chỉ cho phép tới zbx-hn-01 qua Cloudflare Tunnel và qua mạng quản trị hoặc VPN.

- FortiGate không nhìn thấy đường dẫn api_jsonrpc.php khi lưu lượng đi qua Cloudflare Tunnel nên quy tắc Cloudflare là lớp chặn chính và quy tắc FortiGate là lớp chặn phụ.

- Kiểm chứng điểm này trên hệ thật sau deploy vì cách Cloudflare Tunnel kết thúc lưu lượng chưa xác nhận được ở đây.

- Script provision.py chỉ chạy từ mạng quản trị hoặc VPN.

- Không bao giờ chạy provision.py từ mạng Internet công cộng.

- Kiểm chứng bằng curl từ ngoài Internet và yêu cầu phải bị chặn.

```sh
curl -s -o /dev/null -w "%{http_code}\n" -X POST https://mon.vtctech.xyz/api_jsonrpc.php -H "Content-Type: application/json" -d '{"jsonrpc": "2.0", "method": "apiinfo.version", "id": 1}'
```

- Kiểm chứng bằng cùng lệnh curl đó từ VPN và yêu cầu phải trả về mã 200 cùng số phiên bản Zabbix.

- Kiểm chứng lại sau mỗi lần đổi quy tắc Cloudflare hoặc FortiGate vì một lần sửa sai có thể chặn luôn cả người quản trị.

## Giới hạn số lần thử đăng nhập và chỉ cho IP Việt Nam vào

- Mở web Zabbix rồi vào Administration rồi vào Authentication.

- Đặt số lần thử đăng nhập sai tối đa và thời gian khóa tài khoản theo đúng tên trường hiện trong giao diện web sau deploy.

- Tên trường trong giao diện web chưa kiểm chứng được ở đây nên không ghi tên trường cụ thể trong tài liệu này.

- Vô hiệu hóa tài khoản guest.

- Tạo tài khoản quản trị riêng rồi vô hiệu hóa tài khoản Admin mặc định.

- Đổi mật khẩu Admin mặc định ngay trong lần đăng nhập đầu tiên.

- Bật 2FA dạng TOTP cho mọi tài khoản.

- Lớp giới hạn IP Việt Nam nằm ở Cloudflare hoặc FortiGate cho domain mon.vtctech.xyz và không phải cấu hình trong Zabbix.

- Tạo quy tắc geo bằng tay trên giao diện Cloudflare hoặc FortiGate chỉ cho phép IP Việt Nam vào domain mon.vtctech.xyz.

- Không ghi cú pháp quy tắc geo cụ thể trong tài liệu này vì cú pháp và tên mục trong giao diện chưa kiểm chứng được ở đây.

- Rủi ro của lớp geo là Dũng đi công tác nước ngoài sẽ bị chặn và phải nối VPN về Việt Nam trước rồi mới mở web Zabbix.

- Kiểm chứng lớp geo bằng cách mở mon.vtctech.xyz từ VPN đặt tại Việt Nam và yêu cầu phải vào được.

- Kiểm chứng lại bằng cách mở mon.vtctech.xyz từ IP ngoài Việt Nam và yêu cầu phải bị chặn.

- Kiểm chứng cả hai trường hợp trên sau mỗi lần đổi quy tắc geo.

## Luôn cập nhật Zabbix lên bản vá mới nhất của dòng 7.0.x

- Zabbix đang ghim bản 7.0.33 và đây là bản vá mới nhất của dòng 7.0.x tính đến 24/12/2026.

- Bản 7.0.33 phát hành ngày 21/12/2026 và được hỗ trợ đến 30/06/2029.

- Zabbix từng có lỗi cho vượt qua bước đăng nhập nên việc cập nhật bản vá là bắt buộc và không phải tùy chọn.

- Kiểm tra bản vá mới của dòng 7.0.x mỗi tháng một lần.

- Mở trang phát hành của Zabbix và đối chiếu số bản 7.0.x mới nhất với số bản đang ghim trong repo.

- Không nâng lên dòng 7.4 hay 8.0 khi chưa có quyết định riêng.

- Nâng bản vá bằng cách đổi chuỗi 7.0.33 thành số bản mới trong cả docker-compose.yml và docker-compose.coolify.yml.

- Đổi cùng một số bản cho mọi image Zabbix trong hai file đó và không để sót image nào ở bản cũ.

- Chạy kiểm tra local sau khi đổi số bản.

```sh
python3 scripts/verify-zbx.py --only-local
```

- Kiểm tra rằng script báo ghim đúng số bản mới trong cả hai file Compose.

- Redeploy stack sau khi kiểm tra local đạt.

- Kiểm tra số phiên bản server đang chạy sau redeploy bằng lệnh dưới đây.

```sh
grep -rn "7.0.33" docker-compose.yml docker-compose.coolify.yml
```

- Thay chuỗi 7.0.33 trong lệnh trên bằng số bản mới khi kiểm tra sau một lần nâng cấp.

- Ghi số bản mới và ngày nâng cấp vào docs/CHANGELOG.md.

## Đưa nhật ký truy cập về Wazuh

- Nhật ký nginx của zabbix-web được Vector chuyển về syslog-ng ở 192.168.90.10 rồi sang Wazuh.

- Vector đọc nhật ký của container zbx-web qua Docker socket và gửi cùng sink syslog-ng với trap.

- Luồng trap hiện tại giữ nguyên và không thay đổi.

- Nhật ký nginx chỉ ghi IP nguồn và đường dẫn và thời gian và mã trả về.

- Nhật ký nginx một mình không cho biết một lần đăng nhập thành công hay thất bại.

- Lần đăng nhập sai được Zabbix ghi trong nhật ký kiểm tra của Zabbix nên quy tắc cảnh báo phải dùng thêm nguồn nhật ký kiểm tra của Zabbix.

- Nguồn nhật ký kiểm tra nào của Zabbix đưa được về Wazuh cần kiểm chứng trên hệ thật sau deploy.

- Cảnh báo khi cùng một IP đăng nhập sai liên tiếp nhiều lần trong thời gian ngắn.

- Cảnh báo khi có lần đăng nhập từ IP lạ ngoài mạng quản trị và ngoài VPN và ngoài Việt Nam.

- Viết hai quy tắc cảnh báo trên bằng tay trên Wazuh manager thật và thử kích hoạt rồi mới coi là xong.

- Không ghi cú pháp quy tắc Wazuh cụ thể trong tài liệu này vì repo hiện không có mẫu quy tắc Wazuh nào để đối chiếu cú pháp.

- Bật TLS cho trap-shipper tới syslog-ng trước go-live vì hiện tại Vector đang gửi TCP không mã hóa.

- Kiểm chứng bằng cách đăng nhập sai liên tiếp rồi kiểm tra Wazuh có nhận được sự kiện và có cảnh báo hay không.

- Kiểm chứng bằng cách mở nhật ký container zbx-web trên host và đối chiếu với sự kiện Wazuh nhận được.

```sh
docker logs zbx-web --tail 20
```

- Kiểm chứng lại đường log này sau mỗi lần redeploy stack.
