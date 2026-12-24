# Hướng dẫn cài VTC-MON bằng Coolify

- Cài VTC-MON như một app mới trong Coolify, cạnh app `vtc-log-dev`.

- Dùng cùng server `localhost`, cùng project VTCLOG và environment `production`.

- Dùng stack Compose riêng `vtc-zabbix`. Không gộp chung với stack của vtc-log.

- Dùng file `docker-compose.coolify.yml`. Không dùng file `docker-compose.yml` cho bản này.

- File `docker-compose.yml` là bản CLI và vẫn là bản chính. Bản Coolify chỉ khác ở ba điểm bắt buộc.

- Ba điểm khác đó là bí mật bằng biến môi trường thay vì file, web không publish 443, và giữ nguyên 10051 cùng 162/udp.

- Không thao tác trên thiết bị phát sóng đang chạy.

- Làm mọi thử nghiệm trên thiết bị dự phòng hoặc dịch vụ thử, ngoài giờ cao điểm, khi anh Dũng đã đồng ý.

## Kiểm tra trước khi tạo app

- Mở Coolify rồi vào Servers rồi chọn server `localhost`.

- Kiểm tra RAM và ổ còn trống. Zabbix cần khoảng 4 vCPU, RAM 8 đến 16 GB và SSD 200 đến 500 GB.

- Cộng thêm phần Wazuh của `vtc-log-dev` đang chạy chung máy.

- Dừng deploy khi không đủ tài nguyên. Nâng máy hoặc tách máy trước.

- Kiểm tra cổng trên host bằng Terminal của Coolify hoặc SSH vào máy.

- Cổng 443 đã bị proxy của Coolify chiếm. Đó là lý do bản Coolify không publish 443 cho web Zabbix.

- Cổng 10051 và cổng 162/udp phải còn trống. Dừng lại và xử lý trùng cổng trước khi cổng nào đã bị chiếm.

- Đồng bộ NTP trên máy về hệ thống đồng bộ thời gian của Headend.

- Timestamp của probe, Zabbix và hệ thống log sẽ lệch nhau khi không đồng bộ NTP.

- Chuẩn bị sẵn domain thật cho web Zabbix.

- Chuẩn bị sẵn IP hoặc hostname thật của syslog-ng.

- Chuẩn bị sẵn bot Telegram riêng cho Zabbix và chat ID nhóm KTCN. Cần hai thứ này ở bước Telegram, chưa chặn bước deploy.

## Tạo app mới trong Coolify

- Mở Coolify rồi vào Projects rồi chọn project VTCLOG rồi chọn environment `production`.

- Màn hình này đang có một resource là `vtc-log-dev`.

- Bấm nút New Resource ở góc phải trên rồi chọn Application.

- Chọn source GitHub rồi chọn repo `ndung2006/VTC-MON` rồi chọn branch `main`.

- Chọn source tương ứng với quyền của repo. Kiểm tra quyền GitHub App hoặc deploy key trước khi sửa URL repo.

- Chọn Build Pack là Docker Compose.

- Đặt Base Directory là `/`.

- Đặt Docker Compose Location là `/docker-compose.coolify.yml`.

- Không dùng file `/docker-compose.yml` ở đây. File đó là bản CLI, dùng secrets dạng file và publish 443, deploy qua Coolify sẽ lỗi.

- Lưu cấu hình. Chưa bấm Deploy.

## Đặt Compose deployment là Raw

- Mở app vừa tạo rồi vào Advanced rồi vào Docker compose.

- Chọn Compose deployment là Raw.

- Bước này là bắt buộc. Ở chế độ mặc định Coolify sẽ tự sửa ports và networks trong file Compose.

- Ở chế độ Raw thì file `docker-compose.coolify.yml` được áp dụng gần như nguyên vẹn.

- Chế độ Raw giữ đúng publish 10051 và 162/udp.

- Chế độ Raw giữ đúng ba mạng `zbx-backend`, `zbx-front` và `zbx-lan`.

- Chế độ Raw KHÔNG tự gắn service vào mạng của proxy, nên service `zabbix-web` phải tự nối mạng `coolify` trong file Compose, nếu không proxy gọi tới 8386 không được và domain trả 503 dù web trong container trả 200.

## Nhập biến môi trường

- Mở app rồi vào Environment Variables.

- Nhập từng biến dưới đây trong giao diện Coolify.

- Không ghi giá trị thật vào tài liệu hay vào git.

- Đánh dấu biến mật khẩu là Secret theo giao diện Coolify đang hiện.

- Đặt POSTGRES_USER là `zabbix`. Biến này không bắt buộc vì mặc định đã là `zabbix`.

- Đặt POSTGRES_DB là `zabbix`. Biến này không bắt buộc vì mặc định đã là `zabbix`.

- Đặt POSTGRES_PASSWORD bằng mật khẩu mạnh tự sinh. Biến này là bắt buộc và không có giá trị mặc định.

- Đánh dấu POSTGRES_PASSWORD là Secret.

- Compose sẽ lỗi rõ ràng khi chưa đặt POSTGRES_PASSWORD, thay vì chạy với mật khẩu rỗng.

- Đổi mật khẩu sau này thì đổi ở đây rồi Redeploy.

- Đặt SYSLOG_NG_HOST bằng IP hoặc hostname thật của syslog-ng. Biến này là bắt buộc.

- Không tự đặt một IP cho có ở SYSLOG_NG_HOST. Để trống thì trap-shipper trỏ tới hostname `syslog-ng` và sẽ không gửi được.

- Đặt SYSLOG_NG_PORT là `601`. Biến này không bắt buộc vì mặc định đã là `601`.

- Đặt COMPOSE_PROJECT_NAME là `vtc-zabbix`. Biến này không bắt buộc.

- Tên này tách project Compose riêng khỏi `vtc-log`.

- Cứ để Coolify quyết nếu Coolify tự ghi đè tên project. Không cần sửa.

- Đặt ZABBIX_URL bằng URL web hoặc API của Zabbix. Biến này chỉ dùng cho script, không dùng cho Compose.

- Điền ZABBIX_URL sau khi có domain ở bước gán domain cũng được.

- Giữ ZABBIX_API_TOKEN_FILE ở giá trị mặc định là `secrets/zabbix_api_token`.

- Không điền token vào biến này. Script đọc token từ file.

- Không nhập token bot Telegram và chat ID ở đây. Hai thứ này là secret macro của media type Telegram, cấu hình trong web Zabbix.

- Không để token Telegram trong Environment Variables và không để trong git.

- Không nhập community SNMP ở đây. Community là secret macro `{$SNMP_COMMUNITY}` trong Zabbix, đặt ở cấp host bằng API khi provision.

- Không để community trong template, CSV hay Environment Variables.

- Không nhập PSK proxy Khánh Hòa ở GĐA. PSK chỉ dùng khi chạy `docker-compose.proxy.yml` ở phase cuối.

## Gán domain cho web Zabbix

- Mở app rồi vào Domains rồi chọn Add domain.

- Chọn Service là `zabbix-web`.

- Điền domain thật của Dũng. Ví dụ dưới đây chỉ là ví dụ, điền domain thật thay cho ví dụ.

```text
zbx.vtctech.xyz
```

- Đặt Internal port là `8386`.

- Cổng 8386 do entrypoint của service `zabbix-web` thêm vào nginx.conf có sẵn trong image trước khi chạy entrypoint gốc.

- Không mount file nginx.conf từ repo vì Coolify không copy file từ repo vào thư mục app trên host mà chỉ tạo thư mục rỗng cho đường dẫn mount, Docker sẽ tạo nginx.conf thành thư mục và container lỗi mount.

- Nginx trong container vẫn nghe 8080 vì healthcheck có sẵn trong image gọi `http://localhost:8080/ping`, đổi mất 8080 thì container bị báo unhealthy.

- Service này không publish cổng ra host. Coolify route từ proxy của nó tới 8386.

- Bật Force HTTPS.

- Coolify terminate TLS ở proxy của nó rồi mới route tới 8386.

- Chứng chỉ trong `./ssl/ssl.crt` và `./ssl/ssl.key` vẫn cần cho nginx trong container nghe 8443, cổng HTTPS nội bộ mà bản CLI dùng qua `443:8443`.

- Image tự sinh cert tự ký khi chưa có cert nội bộ. Chỉ dùng cert đó để chạy thử, không dùng cho vận hành thật.

- Không gán domain cho các service khác.

- Trap UDP 162 và server 10051 không đi qua proxy hoặc domain của Coolify. Hai cổng này đi thẳng host port đã publish trong file Compose.

## Deploy

- Chưa bật Auto Deploy. Deploy tay lần đầu, kiểm tra đạt rồi mới bật.

- Bấm Deploy trong app.

- Mở Deployment Logs và đợi hoàn tất.

- Lỗi `POSTGRES_PASSWORD must be set` nghĩa là chưa đặt POSTGRES_PASSWORD. Quay lại bước nhập biến môi trường rồi Deploy lại.

- Lỗi trùng cổng 443 nghĩa là chưa chọn đúng file hoặc chưa chọn chế độ Raw. Kiểm tra lại file `docker-compose.coolify.yml` và chế độ Raw. File này không publish 443.

- Container `zbx-postgres` unhealthy thì xem log của nó trước. Đừng restart cả stack vội.

- Kiểm tra trong Coolify rằng app báo Running.

- Kiểm tra rằng các container `zbx-postgres`, `zbx-server`, `zbx-web`, `zbx-snmptraps`, `zbx-agent2` và `zbx-trap-shipper` đều đang chạy.

- Kiểm tra bằng Terminal của Coolify trên server `localhost` bằng lệnh dưới đây.

```sh
docker ps --format '{{.Names}} {{.Status}}'
```

## Đăng nhập lần đầu

- Mở domain đã gán ở bước gán domain. Chỉ mở từ mạng quản trị `10.0.9.0/24` hoặc VPN.

- Đăng nhập bằng tài khoản `Admin` và mật khẩu `zabbix`.

- Đổi mật khẩu Admin ngay.

- Tạo tài khoản quản trị riêng rồi vô hiệu hóa tài khoản `Admin` mặc định.

- Tắt tài khoản `guest`.

- Bật 2FA dạng TOTP cho mọi tài khoản.

- Zabbix tự tạo schema lần đầu chạy.

- Chạy script TimescaleDB của Zabbix để bật nén. Script này là `postgresql/timescaledb/schema.sql`.

- Đặt chính sách nén sau 7 ngày.

- Đặt Housekeeping trong web. History là 30 ngày, Trends là 2 năm, sự kiện là 1 năm.

- Kiểm tra dung lượng DB sau 7 ngày chạy thật thay vì tin mặc định.

## Telegram

- Tạo bot riêng cho Zabbix.

- Cấu hình media type Telegram trong web Zabbix bằng token và chat ID dạng secret macro.

- Gửi tin thử tay và xác nhận nhóm KTCN nhận được tin có tiền tố `[ZBX]`.

## Provision host GĐA

- GĐA chỉ provision FortiGate và switch đã có template có sẵn.

- Các template VTC làm ở GĐB và GĐC. Host thiếu template sẽ được script bỏ qua và báo lỗi rõ ràng.

- Tạo API token trong web Zabbix. Vào User settings rồi vào API tokens.

- Tạo một token riêng cho script, có hạn dùng và quyền tối thiểu.

- Script `provision.py` đọc token từ file `secrets/zabbix_api_token`.

- File này không có trong git và không có sẵn trên host Coolify theo mặc định.

- Tạo file đó trong thư mục repo đã clone của app trên host bằng Terminal của Coolify trên server `localhost`.

- Tìm thư mục app trước khi tạo file. Hoặc chạy script từ máy khác có checkout repo và trỏ `ZABBIX_URL` về domain Zabbix.

- Cách nào cũng được, miễn token không commit vào git và không dán vào log.

- Chạy các lệnh dưới đây để provision.

```sh
printf '<token>' > secrets/zabbix_api_token
chmod 600 secrets/zabbix_api_token
python3 scripts/provision.py --dry-run
python3 scripts/provision.py
```

## Kiểm tra đầy đủ và bật Auto Deploy

- Chạy kiểm tra từ máy có checkout repo hoặc Terminal trên host.

```sh
python3 scripts/verify-zbx.py --only-local
python3 scripts/verify-zbx.py
```

- Kiểm tra tay GĐA bằng băng thông `wan1` của FortiGate. Băng thông phải hiện đúng khoảng 73 Mbps ra như net-poll đã đo.

- Rút một cổng thử trên switch rồi kiểm tra Telegram. Tin phải về trong 2 phút.

- Trigger Disaster và High dùng cửa sổ ngắn. Chỉ Average và Warning dùng cửa sổ 2 đến 3 phút.

- Bật Auto Deploy trong app Coolify chỉ khi tất cả đã đạt.

- Auto Deploy sẽ redeploy mỗi lần push lên `main`. Đừng push thử lên `main` khi chưa muốn redeploy.

## Sao lưu

- Đặt `pg_dump` hằng ngày sang NAS ở chế độ chỉ ghi thêm.

- Kèm kho git cấu hình theo bản sao lưu.

- Thử khôi phục mỗi quý.

## Đưa MIB và chứng chỉ lên host

- Thư mục `./mibs` và `./ssl` trong repo chỉ có README.

- MIB của hãng và cert không commit vào git.

- Sau lần deploy đầu, đưa MIB vào `./mibs`.

- Đưa cert vào `./ssl/ssl.crt` và `./ssl/ssl.key` trong thư mục repo đã clone của app trên host.

- Dùng Terminal của Coolify hoặc `docker cp` hoặc scp tới đúng thư mục đó.

- Redeploy app để container nhận volume mới.

- Đường dẫn thư mục app đã clone trên host phụ thuộc vào Coolify.

- Kiểm tra bằng Terminal trên server trước khi copy. Đừng đoán đường dẫn.

- Stack vẫn chạy được để thử khi chưa có MIB hoặc cert.

- Web dùng cert tự ký của image khi chưa có cert.

- Trap hiện OID số thay vì tên khi chưa có MIB.

- Bổ sung MIB và cert sau ở GĐB. Hai thứ này không chặn GĐA.

## Đặt file cấu hình Vector lên host

- Coolify không copy file từ repo vào thư mục app trên host mà chỉ tạo thư mục rỗng cho đường dẫn mount.

- Vì vậy file `./trap-shipper/vector.toml` trong repo không tự tới được container, trên host nó bị tạo thành thư mục và Vector không đọc được cấu hình.

- Trước khi Redeploy, xóa thư mục đó trên host rồi tải file thật từ repo về đúng chỗ đó.

```bash
rmdir /data/coolify/applications/tqdkztmp180wpfzzoyzzrhug/trap-shipper/vector.toml
```

```bash
curl -sL https://raw.githubusercontent.com/ndung2006/VTC-MON/main/trap-shipper/vector.toml -o /data/coolify/applications/tqdkztmp180wpfzzoyzzrhug/trap-shipper/vector.toml
```

- Kiểm tra file đã về đúng dạng file, không phải thư mục.

```bash
ls -la /data/coolify/applications/tqdkztmp180wpfzzoyzzrhug/trap-shipper/
```

- Sau đó Redeploy app rồi kiểm tra log của trap-shipper.

```bash
docker logs zbx-trap-shipper --tail 20
```

- Vector chạy đúng thì log không còn lỗi đọc cấu hình và trap được gửi sang syslog-ng.

- Mỗi lần sửa `vector.toml` trong repo thì tải lại file lên host rồi Redeploy.

## Luật FortiGate

- Khai báo luật cụ thể theo IP. Không dùng any-any.

- Cho zbx-hn-01 đi tới các dải thiết bị bằng UDP 161, ICMP, TCP 10050 và các cổng dịch vụ cần kiểm tra.

- Cho thiết bị đi tới zbx-hn-01 bằng UDP 162.

- Cho proxy Khánh Hòa đi tới zbx-hn-01 bằng TCP 10051.

- Cho zbx-hn-01 đi tới `api.telegram.org` bằng cổng 443. Đây là đường duy nhất ra Internet.

- Cho người dùng đi tới zbx-hn-01 bằng TCP 443 qua domain và proxy Coolify.

- Dải `192.169.30.0/24` là dải public dùng nội bộ. Dải này đã chốt đúng ngày 23/12/2026.

- Không route hoặc NAT dải `192.169.30.0/24` ra Internet.

- Không sửa dải này thành `192.168.30.x`.

## Những gì không làm qua Coolify

- Không dùng Coolify để quản lý stack `vtc-log`. Đó là app riêng, đã chạy rồi, đừng động vào.

- Không bấm prune hoặc clean trong Coolify khi stack này đang chạy. Thao tác đó có thể dọn volume hoặc network của Compose ngoài Coolify.

- Không để Coolify tự restart Docker hoặc update Docker mà không báo trước. Stack Zabbix sẽ dừng theo.

- Không deploy bản proxy Khánh Hòa qua Coolify ở GĐA. File đó là `docker-compose.proxy.yml`.

- Proxy làm ở phase cuối, trên máy riêng tại trạm, sau nghiệm thu Hà Nội.

## Khôi phục khi lỗi

- Lỗi đăng nhập web thì kiểm tra lại domain, internal port 8386 và Force HTTPS.

- Lỗi trùng cổng thì kiểm tra lại file Compose và chế độ Raw.

- Lỗi mật khẩu DB thì kiểm tra lại biến POSTGRES_PASSWORD trong Environment Variables.

- Lỗi trap hiện OID số thì đưa MIB vào `./mibs` rồi Redeploy.

- Lỗi không có tin Telegram thì kiểm tra lại token và chat ID dạng secret macro trong web Zabbix.

- Sau một thay đổi lỗi hoặc hết thời gian, kiểm tra trạng thái hiện tại bằng lệnh đọc trước khi thử lại. Lần thử đầu có thể đã hoàn tất.
