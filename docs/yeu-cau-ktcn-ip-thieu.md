# Yêu cầu KTCN: Bổ sung IP và thông tin thiết bị cho VTC-MON

## Bối cảnh

- GĐA VTC-MON đã xong và đã push lên repo VTC-MON

- Danh mục thiết bị có 73 host

- 27 host đã có IP và sẵn sàng đưa vào giám sát

- 46 host còn thiếu IP nên chưa đưa vào giám sát được

- KTCN điền IP và trả lời các câu hỏi dưới đây thì GĐA mới deploy thật được

## Hà Nội: Máy giám sát

- `zbx-hn-01`: Máy chạy Zabbix server, IP quản trị:

## Hà Nội: Headend

- `mux-prostream-9100-main`: Mux Harmonic ProStream 9100 chính trong cặp 1+1, IP:

- `mux-prostream-9100-backup`: Mux Harmonic ProStream 9100 dự phòng trong cặp 1+1, IP:

- `nmx-main`: Máy NMX chính chạy Windows Server 2012, IP:

- `nmx-backup`: Máy NMX dự phòng chạy Windows Server 2012, IP:

- `ca-irdeto`: Máy chủ CA Irdeto, IP:

- `ca-vicas`: Máy chủ CA ViCAS, IP:

- `ca-sumavision`: Máy chủ CA Sumavision, IP:

- `psi-si-server`: Máy chủ PSI/SI, IP:

- `luu-chieu`: Máy lưu chiểu, IP:

- `nas-headend`: NAS Headend, IP:

- `ntp-headend`: Hệ thống đồng bộ thời gian Headend, IP:

## Hà Nội: Mạng

- `switch-cisco-hn-01`: Switch Cisco, IP hiện ghi ".99" chưa đủ octet, IP đầy đủ:

- `switch-dieu-khien-hn`: Switch điều khiển, IP:

- `switch-data-headend`: Switch dữ liệu Headend, IP:

## Hà Nội: Uplink Ku

- `ut4514-ku-main`: Upconverter UT-4514 chính, IP:

- `ut4514-ku-backup`: Upconverter UT-4514 dự phòng, IP:

- `twta-cpi-ku-main`: TWTA CPI 750W chính trong cặp 1+1, IP:

- `twta-cpi-ku-backup`: TWTA CPI 750W dự phòng trong cặp 1+1, IP:

## Hà Nội: Uplink băng C

- `dm240xr-c-01`: Điều chế Comtech DM240XR băng C số 1 trong cụm 4+1, IP:

- `dm240xr-c-02`: Điều chế Comtech DM240XR băng C số 2 trong cụm 4+1, IP:

- `dm240xr-c-03`: Điều chế Comtech DM240XR băng C số 3 trong cụm 4+1, IP:

- `dm240xr-c-04`: Điều chế Comtech DM240XR băng C số 4 trong cụm 4+1, IP:

- `dm240xr-c-05`: Điều chế Comtech DM240XR băng C dự phòng trong cụm 4+1, IP:

- `sspa-c`: Bộ khuếch đại SSPA băng C, IP:

- `lnb-c`: LNB băng C, IP:

## Hà Nội: Phụ trợ

- `ups-headend`: UPS Headend, IP (chỉ điền nếu UPS có card SNMP):

- `dieu-hoa-phong-may`: Cảm biến nhiệt độ phòng máy, IP:

## Trạm Khánh Hòa

- `proview-7100-kh-01`: IRD Harmonic ProView 7100 chính, IP:

- `proview-7100-kh-02`: IRD Harmonic ProView 7100 dự phòng, IP:

- `dm-kh-01`: Điều chế Comtech DM240 trạm Khánh Hòa số 1, IP:

- `dm-kh-02`: Điều chế Comtech DM240 trạm Khánh Hòa số 2, IP:

- `dm-kh-03`: Điều chế Comtech DM240 trạm Khánh Hòa số 3, IP:

- `dm-kh-04`: Điều chế Comtech DM240 trạm Khánh Hòa số 4, IP:

- `upconverter-kh-01`: Upconverter trạm Khánh Hòa số 1, IP:

- `upconverter-kh-02`: Upconverter trạm Khánh Hòa số 2, IP:

- `upconverter-kh-03`: Upconverter trạm Khánh Hòa số 3, IP:

- `upconverter-kh-04`: Upconverter trạm Khánh Hòa số 4, IP:

- `twt-kh-main`: TWT 1/25 kW chính trong cặp 1:1, IP:

- `twt-kh-backup`: TWT 1/25 kW dự phòng trong cặp 1:1, IP:

- `cpi-kh-01`: CPI 750W chính, IP:

- `cpi-kh-02`: CPI 750W dự phòng, IP:

- `acu-kh`: ACU anten NWIEE kèm tracking receiver, IP:

- `switch-2960x-kh`: Switch Cisco 2960X trạm Khánh Hòa, IP:

- `control-pc-kh`: Máy tính điều khiển trạm Khánh Hòa, IP:

- `kenh-quang-hn-kh`: Kênh quang Hà Nội Khánh Hòa, IP đầu xa:

## Câu hỏi kèm theo

- Upconverter UT-4514, TWTA CPI, upconverter Khánh Hòa và ACU có cổng Ethernet không hay chỉ có cổng serial

- NMX và 3 máy chủ CA đang chạy Windows Server bản nào

- File MIB của Electra X2, SM-6620, UT-4514, TWTA CPI và Bridge Technologies 5.3 đang ở đâu

- Cấu hình thật của máy zbx-hn-01 gồm CPU, RAM và dung lượng ổ

- IP của syslog-ng để điền biến SYSLOG_NG_HOST

- Trong mỗi cặp chính dự phòng thì hiện tại bên nào đang là chính

## Cách trả lại

- Điền IP vào cột ip của file inventory/thiet-bi.csv rồi gửi lại file

- Hoặc trả lại danh sách theo tên host trong tài liệu này

- Ghi rõ thiết bị nào chỉ có serial và không có IP
