#!/usr/bin/env python3
"""VTC-MON — provision.py (GĐA)

Đọc inventory/thiet-bi.csv, tạo/cập nhật host trong Zabbix qua API.
Chạy lại nhiều lần KHÔNG tạo trùng (idempotent): host đã có thì chỉ
cập nhật khi group/interface/template/tag khác với CSV.

Bảo mật:
- Chỉ dùng API token đọc từ FILE (secrets/zabbix_api_token hoặc
  biến môi trường ZABBIX_API_TOKEN_FILE). KHÔNG nhận token qua
  tham số dòng lệnh, KHÔNG in token ra log.
- Script KHÔNG BAO GIỜ đặt giá trị cho macro {$SNMP_COMMUNITY}.
  Interface SNMP chỉ tham chiếu macro "{$SNMP_COMMUNITY}" — giá
  trị thật là secret macro, cấu hình riêng trong web Zabbix.
  (P0-7 trong docs/kiem-tra-thiet-ke-2026-12-23.md)

Cách dùng:
    python3 scripts/provision.py --dry-run
    python3 scripts/provision.py
    python3 scripts/provision.py --only-host fortigate --dry-run

Yêu cầu: ZABBIX_URL trong môi trường hoặc .env (ví dụ
https://zbx-hn-01/). Template trong CSV phải đã tồn tại trong
Zabbix — host nào thiếu template sẽ bị BỎ QUA và tính là lỗi,
không tạo host "trần" không template. Ở GĐA chỉ template có sẵn
(FortiGate, Cisco IOS, Linux/Windows) mới tồn tại; các template
VTC* sẽ có ở GĐB/GĐC — đó là hành vi đúng, không phải lỗi script.

Chỉ dùng thư viện chuẩn Python (urllib, csv, json). Không cần
cài thêm gì trên zbx-hn-01.
"""

import argparse
import csv
import ipaddress
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = REPO_ROOT / "inventory" / "thiet-bi.csv"

# zone trong CSV -> nhóm host trong Zabbix (theo thiết kế gốc).
ZONE_GROUPS = {
    "headend": "VTC/Headend",
    "ca": "VTC/CA",
    "uplink-ku": "VTC/Uplink-HN-Ku",
    "uplink-c": "VTC/Uplink-HN-C",
    "tram-kh": "VTC/Tram-KhanhHoa",
    "mang": "VTC/Mang",
    "maychu": "VTC/MayChu",
    "phutro": "VTC/PhuTro",
}

ROLES = {"main", "backup"}


class ZabbixAPI:
    """Client JSON-RPC tối thiểu cho Zabbix 7.0, chỉ dùng stdlib."""

    def __init__(self, url, token):
        self.url = url.rstrip("/") + "/api_jsonrpc.php"
        self.token = token
        self._id = 0

    def call(self, method, params=None):
        self._id += 1
        payload = json.dumps(
            {
                "jsonrpc": "2.0",
                "method": method,
                "params": params or {},
                "id": self._id,
                "auth": self.token,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=payload, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code} khi gọi {method}: {exc.read()[:200]!r}")
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Không nối được Zabbix API ({self.url}): {exc.reason}")
        if "error" in body:
            err = body["error"]
            raise RuntimeError(f"Zabbix API {method} lỗi: {err.get('message')} {err.get('data', '')}")
        return body.get("result")

    def get_group_id(self, name):
        res = self.call("hostgroup.get", {"filter": {"name": [name]}})
        if res:
            return res[0]["groupid"]
        created = self.call("hostgroup.create", {"name": name})
        return created["groupids"][0]

    def get_template_id(self, name):
        res = self.call("template.get", {"filter": {"host": [name]}})
        return res[0]["templateid"] if res else None

    def get_proxy_id(self, name):
        res = self.call("proxy.get", {"filter": {"host": [name]}})
        return res[0]["proxyid"] if res else None

    def get_host(self, name):
        res = self.call(
            "host.get",
            {
                "filter": {"host": [name]},
                "selectGroups": ["groupid"],
                "selectParentTemplates": ["templateid"],
                "selectInterfaces": ["interfaceid", "type", "main", "useip", "ip", "port"],
                "selectTags": ["tag", "value"],
                "selectProxy": ["proxyid"],
            },
        )
        return res[0] if res else None


def interface_for(row):
    """Chọn interface chính theo template.

    SNMP -> interface SNMP (port 161), community chỉ là tham chiếu
    macro {$SNMP_COMMUNITY}, KHÔNG phải giá trị thật.
    Còn lại -> interface agent (port 10050); các check ICMP/TCP
    dùng IP của interface này.
    """
    template = row["template"]
    if "SNMP" in template or template.startswith("VTC Comtech") or template.startswith("VTC Tandberg"):
        return {
            "type": "2",
            "main": "1",
            "useip": "1",
            "ip": row["ip"],
            "dns": "",
            "port": "161",
            "details": {"version": "2", "bulk": "1", "community": "{$SNMP_COMMUNITY}"},
        }
    return {
        "type": "1",
        "main": "1",
        "useip": "1",
        "ip": row["ip"],
        "dns": "",
        "port": "10050",
    }


def tags_for(row):
    tags = [
        {"tag": "site", "value": row["site"]},
        {"tag": "zone", "value": row["zone"]},
        {"tag": "role", "value": row["role"]},
        {"tag": "criticality", "value": row["criticality"]},
    ]
    if row.get("pair"):
        tags.append({"tag": "pair", "value": row["pair"]})
    return tags


def host_is_same(existing, group_id, interface, template_id, tags, proxy_id):
    """So sánh host hiện có với trạng thái mong muốn (đủ để quyết
    định có cần update không)."""
    if {g["groupid"] for g in existing.get("groups", [])} != {group_id}:
        return False
    if {t["templateid"] for t in existing.get("parentTemplates", [])} != {template_id}:
        return False
    existing_tags = {(t["tag"], t["value"]) for t in existing.get("tags", [])}
    if existing_tags != {(t["tag"], t["value"]) for t in tags}:
        return False
    existing_proxy = (existing.get("proxy") or {}).get("proxyid") or None
    if existing_proxy != proxy_id:
        return False
    ifaces = existing.get("interfaces", [])
    if len(ifaces) != 1:
        return False
    iface = ifaces[0]
    if (
        iface.get("type") != interface["type"]
        or iface.get("ip") != interface["ip"]
        or iface.get("port") != interface["port"]
    ):
        return False
    return True


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for i, row in enumerate(rows, start=2):
        row = {k: (v or "").strip() for k, v in row.items()}
        rows[i - 2] = row
        if not row.get("host"):
            raise ValueError(f"{path}:{i}: thiếu cột host")
        if row.get("zone") not in ZONE_GROUPS:
            raise ValueError(f"{path}:{i}: zone {row.get('zone')!r} không có trong {sorted(ZONE_GROUPS)}")
        if row.get("role") not in ROLES:
            raise ValueError(f"{path}:{i}: role {row.get('role')!r} phải là main hoặc backup")
        if row.get("criticality") not in {"1", "2", "3"}:
            raise ValueError(f"{path}:{i}: criticality {row.get('criticality')!r} phải là 1, 2 hoặc 3")
        if not row.get("template"):
            raise ValueError(f"{path}:{i}: thiếu cột template")
        ip = row.get("ip", "")
        if ip:
            # Dải 192.169.30.x là dải public dùng nội bộ (đã chốt
            # đúng ngày 23/12/2026) — ipaddress chấp nhận vì nó là
            # IPv4 hợp lệ; không từ chối chỉ vì không phải RFC 1918.
            try:
                ipaddress.ip_address(ip)
            except ValueError:
                raise ValueError(f"{path}:{i}: IP {ip!r} không hợp lệ")
    return rows


def read_token(token_file):
    path = Path(token_file)
    if not path.is_file():
        raise RuntimeError(
            f"Không thấy file API token: {path}\n"
            "Tạo token trong web Zabbix (User settings -> API tokens,\n"
            "một token riêng cho script, có hạn dùng) rồi lưu vào file đó.\n"
            "Xem secrets/README.md."
        )
    token = path.read_text(encoding="utf-8").strip()
    if not token:
        raise RuntimeError(f"File API token rỗng: {path}")
    return token


def main():
    parser = argparse.ArgumentParser(description="Provision host VTC-MON từ CSV qua Zabbix API.")
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Đường dẫn inventory CSV.")
    parser.add_argument("--url", default=os.environ.get("ZABBIX_URL", ""), help="URL Zabbix (mặc định lấy ZABBIX_URL).")
    parser.add_argument(
        "--token-file",
        default=os.environ.get("ZABBIX_API_TOKEN_FILE", "secrets/zabbix_api_token"),
        help="File chứa API token (mặc định secrets/zabbix_api_token).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in hành động, không gọi API ghi.")
    parser.add_argument("--only-host", default="", help="Chỉ xử lý host khớp regex này.")
    args = parser.parse_args()

    try:
        rows = load_csv(args.csv)
    except (OSError, ValueError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 2

    only = re.compile(args.only_host) if args.only_host else None
    rows = [r for r in rows if not only or only.search(r["host"])]

    stats = {"created": 0, "updated": 0, "unchanged": 0, "skipped": 0, "error": 0}

    # Dry-run chỉ kiểm tra CSV, không cần URL hay token.
    if args.dry_run:
        print(f"[dry-run] CSV: {args.csv} ({len(rows)} host sau lọc)")
        print("[dry-run] Không gọi API ghi; chỉ kiểm tra CSV và in hành động dự kiến.")
        for row in rows:
            if not row.get("ip"):
                print(f"  BỎ QUA {row['host']}: chưa có IP (KTCN chưa điền)")
                stats["skipped"] += 1
            else:
                print(f"  DỰ KIẾN {row['host']} ({row['ip']}): group {ZONE_GROUPS[row['zone']]}, template {row['template']}")
        print(f"Tóm tắt dry-run: {stats['skipped']} bỏ qua (chưa có IP), {len(rows) - stats['skipped']} đủ IP để provision.")
        return 0

    if not args.url:
        print("LỖI: thiếu URL Zabbix. Đặt biến môi trường ZABBIX_URL hoặc --url.", file=sys.stderr)
        return 2

    try:
        token = read_token(args.token_file)
        api = ZabbixAPI(args.url, token)
        version = api.call("apiinfo.version")
    except RuntimeError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    print(f"Zabbix API: {args.url} (version {version})")

    group_cache = {}
    template_cache = {}
    proxy_cache = {}

    for row in rows:
        host = row["host"]
        if not row.get("ip"):
            print(f"BỎ QUA {host}: chưa có IP (KTCN chưa điền)")
            stats["skipped"] += 1
            continue
        try:
            group_name = ZONE_GROUPS[row["zone"]]
            if group_name not in group_cache:
                group_cache[group_name] = api.get_group_id(group_name)
            group_id = group_cache[group_name]

            if row["template"] not in template_cache:
                template_cache[row["template"]] = api.get_template_id(row["template"])
            template_id = template_cache[row["template"]]
            if not template_id:
                print(f"LỖI {host}: template {row['template']!r} chưa có trong Zabbix (làm ở GĐB/GĐC) — bỏ qua host này")
                stats["error"] += 1
                continue

            proxy_id = None
            if row.get("proxy"):
                if row["proxy"] not in proxy_cache:
                    proxy_cache[row["proxy"]] = api.get_proxy_id(row["proxy"])
                proxy_id = proxy_cache[row["proxy"]]
                if not proxy_id:
                    print(f"LỖI {host}: proxy {row['proxy']!r} chưa có trong Zabbix (phase cuối) — bỏ qua host này")
                    stats["error"] += 1
                    continue

            interface = interface_for(row)
            tags = tags_for(row)
            existing = api.get_host(host)
            if existing is None:
                params = {
                    "host": host,
                    "groups": [{"groupid": group_id}],
                    "interfaces": [interface],
                    "templates": [{"templateid": template_id}],
                    "tags": tags,
                    "status": "0",
                }
                if proxy_id:
                    params["proxy_hostid"] = proxy_id
                api.call("host.create", params)
                print(f"TẠO {host} ({row['ip']})")
                stats["created"] += 1
            elif host_is_same(existing, group_id, interface, template_id, tags, proxy_id):
                print(f"KHÔNG ĐỔI {host}")
                stats["unchanged"] += 1
            else:
                # Cập nhật interface PHẢI kèm interfaceid có sẵn, nếu
                # không Zabbix sẽ tạo thêm interface mới mỗi lần chạy
                # (mất tính idempotent).
                interface_update = dict(interface)
                if existing.get("interfaces"):
                    interface_update["interfaceid"] = existing["interfaces"][0]["interfaceid"]
                params = {
                    "hostid": existing["hostid"],
                    "groups": [{"groupid": group_id}],
                    "interfaces": [interface_update],
                    "templates": [{"templateid": template_id}],
                    "tags": tags,
                    # "0" = không qua proxy; thiếu khóa này thì proxy
                    # cũ vẫn còn gắn trên host.
                    "proxy_hostid": proxy_id or "0",
                }
                api.call("host.update", params)
                print(f"CẬP NHẬT {host} ({row['ip']})")
                stats["updated"] += 1
        except RuntimeError as exc:
            print(f"LỖI {host}: {exc}", file=sys.stderr)
            stats["error"] += 1

    print(
        "Tóm tắt: tạo {created}, cập nhật {updated}, không đổi {unchanged}, "
        "bỏ qua (chưa có IP) {skipped}, lỗi {error}".format(**stats)
    )
    return 1 if stats["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
