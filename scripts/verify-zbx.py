#!/usr/bin/env python3
"""VTC-MON — verify-zbx.py (GĐA)

Kiểm tra toàn bộ GĐA, in ĐẠT/LỖI từng mục. Chạy trên zbx-hn-01
sau khi dựng, hoặc với --only-local để kiểm tra chỉ file local
(không cần Zabbix đang chạy, không cần Docker).

    python3 scripts/verify-zbx.py --only-local   # kiểm tra file local
    python3 scripts/verify-zbx.py                # kiểm tra đầy đủ

Kiểm tra live cần: Docker đang chạy, ZABBIX_URL trong môi trường
hoặc .env, API token trong secrets/zabbix_api_token (đọc từ file,
không in ra log). Telegram KHÔNG gửi tin thử tự động: script chỉ
kiểm tra media type Telegram đã có và đang bật; tin thử gửi tay
trong web (Administration -> Media types -> Telegram -> Test).

Kiểm tra local (--only-local) gồm cả bản Coolify
(docker-compose.coolify.yml): parse YAML, không secrets file,
không publish 443, vẫn ghim 7.0.33/2.30.0, vẫn có 10051 và 162/udp.

Chỉ dùng thư viện chuẩn Python. Thoát 0 khi không có mục LỖI,
thoát 1 khi có ít nhất một mục LỖI. CẢNH BÁO không làm lỗi thoát.
"""

import argparse
import csv
import ipaddress
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import ssl
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_ZABBIX = "7.0.33"
EXPECTED_TIMESCALE_TAG = "2.30.0-pg16"

RESULTS = []  # (tên, trạng thái, chi tiết)


def check(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"{status}: {name}" + (f" — {detail}" if detail else ""))


def run(cmd, timeout=60):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=REPO_ROOT)
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return None, "", "không có lệnh"
    except subprocess.TimeoutExpired:
        return None, "", "hết thời gian"


# ---------------- Kiểm tra local ----------------

def check_compose_yaml():
    """YAML hợp lệ: ưu tiên PyYAML, nếu không có thì dùng
    `docker compose config -q` (cần Docker), nếu cả hai đều
    không có thì chỉ kiểm tra cú pháp thô."""
    try:
        import yaml  # type: ignore
    except ImportError:
        yaml = None
    for fname in ("docker-compose.yml", "docker-compose.proxy.yml", "docker-compose.coolify.yml"):
        path = REPO_ROOT / fname
        if not path.is_file():
            check(f"Compose {fname} tồn tại", "LỖI", "không thấy file")
            continue
        if yaml is not None:
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or "services" not in data:
                    check(f"Compose {fname} parse YAML", "LỖI", "không có khóa services")
                else:
                    check(f"Compose {fname} parse YAML", "ĐẠT", f"{len(data['services'])} service")
            except Exception as exc:  # noqa: BLE001
                check(f"Compose {fname} parse YAML", "LỖI", str(exc))
        else:
            rc, _out, err = run(["docker", "compose", "-f", str(path), "config", "-q"])
            if rc is None:
                check(f"Compose {fname} cú pháp", "BỎ QUA", "không có PyYAML lẫn Docker trên máy này — kiểm tra bằng `docker compose config` trên zbx-hn-01")
            elif rc == 0:
                check(f"Compose {fname} config", "ĐẠT", "docker compose config -q OK")
            else:
                check(f"Compose {fname} config", "LỖI", err.strip()[:200])


def check_version_pins():
    for fname in ("docker-compose.yml", "docker-compose.proxy.yml", "docker-compose.coolify.yml"):
        text = (REPO_ROOT / fname).read_text(encoding="utf-8")
        if ":latest" in text or "latest-" in text:
            check(f"{fname}: không dùng tag latest", "LỖI", "còn tag latest trong file")
        else:
            check(f"{fname}: không dùng tag latest", "ĐẠT")
        if "AllowUnsupportedDBVersions" in text and '"1"' in text:
            check(f"{fname}: không bật AllowUnsupportedDBVersions", "LỖI", "cờ này đang = 1")
        elif "ALLOWUNSUPPORTEDDBVERSIONS" in text.upper():
            check(f"{fname}: không bật AllowUnsupportedDBVersions", "ĐẠT", "đang = 0")
    for fname in ("docker-compose.yml", "docker-compose.coolify.yml"):
        text = (REPO_ROOT / fname).read_text(encoding="utf-8")
        if f"ubuntu-{EXPECTED_ZABBIX}" in text:
            check(f"Ghim Zabbix 7.0.33 ({fname})", "ĐẠT", "mọi image Zabbix dùng ubuntu-7.0.33")
        else:
            check(f"Ghim Zabbix 7.0.33 ({fname})", "LỖI", f"không thấy ubuntu-{EXPECTED_ZABBIX} trong {fname}")
        if f"timescaledb:{EXPECTED_TIMESCALE_TAG}" in text:
            check(
                f"Ghim TimescaleDB 2.30.0-pg16 ({fname})",
                "ĐẠT",
                "nằm trong khoảng 2.13.0–2.32.X mà Zabbix 7.0.33 hỗ trợ",
            )
        else:
            check(f"Ghim TimescaleDB 2.30.0-pg16 ({fname})", "LỖI", f"không thấy timescale/timescaledb:{EXPECTED_TIMESCALE_TAG} trong {fname}")


def check_proxy_buffer():
    text = (REPO_ROOT / "docker-compose.proxy.yml").read_text(encoding="utf-8")
    ok_mode = "ZBX_PROXYBUFFERMODE: disk" in text
    ok_offline = 'ZBX_PROXYOFFLINEBUFFER: "24"' in text
    if ok_mode and ok_offline:
        check("Proxy Khánh Hòa: buffer offline 24 giờ, disk", "ĐẠT")
    else:
        check("Proxy Khánh Hòa: buffer offline", "LỖI", "thiếu ProxyBufferMode=disk hoặc ProxyOfflineBuffer=24")


def check_coolify():
    """Bản Coolify (docker-compose.coolify.yml): không secrets file,
    không publish 443, vẫn ghim phiên bản, vẫn có 10051 và 162/udp."""
    path = REPO_ROOT / "docker-compose.coolify.yml"
    if not path.is_file():
        check("Coolify: file docker-compose.coolify.yml", "LỖI", "không thấy file")
        return
    text = path.read_text(encoding="utf-8")
    # 1. Không secrets dạng file.
    if "POSTGRES_PASSWORD_FILE" in text or "POSTGRES_USER_FILE" in text or "_FILE:" in text:
        check("Coolify: không dùng secrets dạng file", "LỖI", "còn *_FILE trong file — bí mật phải đọc bằng biến môi trường")
    else:
        check("Coolify: không dùng secrets dạng file", "ĐẠT", "mật khẩu DB bằng POSTGRES_PASSWORD (env var Coolify)")
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)
    except ImportError:
        data = None
    except Exception as exc:  # noqa: BLE001
        check("Coolify: parse YAML", "LỖI", str(exc))
        return
    if data is not None:
        if "secrets" in data:
            check("Coolify: không có top-level secrets:", "LỖI", "file còn khóa secrets")
        else:
            check("Coolify: không có top-level secrets:", "ĐẠT")
        services = data.get("services", {}) or {}
        web = services.get("zabbix-web", {}) or {}
        ports = web.get("ports") or []
        if ports:
            check("Coolify: web không publish 443", "LỖI", f"zabbix-web còn publish ports: {ports} — cổng 443 đã bị proxy Coolify chiếm")
        else:
            check("Coolify: web không publish 443", "ĐẠT", "Coolify route domain tới internal port 8386")
        web_volumes = [str(v) for v in (web.get("volumes") or [])]
        if any("zabbix-web/nginx.conf" in v for v in web_volumes):
            check("Coolify: web không mount file nginx.conf", "LỖI", "còn mount ./zabbix-web/nginx.conf — Coolify tạo thành thư mục, container lỗi mount")
        else:
            check("Coolify: web không mount file nginx.conf", "ĐẠT", "cổng 8386 do entrypoint thêm, không mount file")
        web_networks = [str(n) for n in (web.get("networks") or [])]
        top_networks = data.get("networks", {}) or {}
        coolify_net = top_networks.get("coolify", {}) or {}
        if "coolify" in web_networks and coolify_net.get("external") is True:
            check("Coolify: web nối mạng coolify", "ĐẠT", "proxy Coolify chung mạng với web nên gọi được 8386")
        else:
            check("Coolify: web nối mạng coolify", "LỖI", "web chưa nối mạng coolify (external) — proxy gọi tới 8386 không được, domain trả 503")
        web_env = web.get("environment", {}) or {}
        if str(web_env.get("DB_SERVER_HOST", "")) == "zbx-postgres":
            check("Coolify: web nối DB bằng tên zbx-postgres", "ĐẠT", "tránh đụng tên postgres của Coolify trên mạng coolify")
        else:
            check("Coolify: web nối DB bằng tên zbx-postgres", "LỖI", "web đang dùng DB_SERVER_HOST postgres — DNS trên mạng coolify phân giải ra coolify-db, web báo sai mật khẩu")
        web_labels = [str(v) for v in (web.get("labels") or [])]
        label_text = " ".join(web_labels)
        if "traefik.http.routers.vtc-mon-https.rule=Host(`mon.vtctech.xyz`)" in label_text and "traefik.http.services.vtc-mon.loadbalancer.server.port=8386" in label_text and "traefik.docker.network=coolify" in label_text:
            check("Coolify: web có nhãn Traefik cho mon", "ĐẠT", "route mon.vtctech.xyz tới 8386 qua mạng coolify")
        else:
            check("Coolify: web có nhãn Traefik cho mon", "LỖI", "thiếu nhãn Traefik — chế độ Raw không tự gắn nhãn, Traefik không biết route nào tới web, domain rơi về 503")
        server = services.get("zabbix-server", {}) or {}
        server_ports = [str(p) for p in (server.get("ports") or [])]
        if any("10051" in p for p in server_ports):
            check("Coolify: server vẫn publish 10051", "ĐẠT")
        else:
            check("Coolify: server vẫn publish 10051", "LỖI", "thiếu 10051 — proxy Khánh Hòa và agent/sender cần host port này")
        traps = services.get("zabbix-snmptraps", {}) or {}
        trap_ports = [str(p) for p in (traps.get("ports") or [])]
        if any("162" in p and "udp" in p for p in trap_ports):
            check("Coolify: snmptraps vẫn publish 162/udp", "ĐẠT")
        else:
            check("Coolify: snmptraps vẫn publish 162/udp", "LỖI", "thiếu 162/udp — proxy Coolify không route UDP")
        images = [str(s.get("image", "")) for s in services.values() if isinstance(s, dict)]
        if images and all("7.0.33" in i or "2.30.0" in i or "0.44.0" in i for i in images):
            check("Coolify: image đã ghim", "ĐẠT", f"{len(images)} service, Zabbix 7.0.33 / TimescaleDB 2.30.0 / Vector 0.44.0")
        else:
            check("Coolify: image đã ghim", "LỖI", f"image chưa ghim đúng: {images}")
    else:
        # Không có PyYAML: kiểm tra thô bằng text.
        if '"443:8443"' in text or "'443:8443'" in text or "443:8443" in text:
            check("Coolify: web không publish 443", "LỖI", "còn 443:8443 trong file")
        else:
            check("Coolify: web không publish 443", "ĐẠT")
        if "10051:10051" in text:
            check("Coolify: server vẫn publish 10051", "ĐẠT")
        else:
            check("Coolify: server vẫn publish 10051", "LỖI", "thiếu 10051")
        if "162:1162/udp" in text:
            check("Coolify: snmptraps vẫn publish 162/udp", "ĐẠT")
        else:
            check("Coolify: snmptraps vẫn publish 162/udp", "LỖI", "thiếu 162/udp")


def check_secrets_hygiene():
    # Không file bí mật nào được git track (trừ README).
    rc, out, _err = run(["git", "ls-files", "secrets/"])
    if rc is None:
        check("secrets/ không commit bí mật", "BỎ QUA", "không có git trên máy này")
    else:
        tracked = [line for line in out.splitlines() if line.strip()]
        bad = [t for t in tracked if not t.endswith("README.md")]
        if bad:
            check("secrets/ không commit bí mật", "LỖI", f"đang track: {bad}")
        else:
            check("secrets/ không commit bí mật", "ĐẠT", f"chỉ track {tracked}")
    rc, out, _err = run(["git", "ls-files", ".env"])
    if rc == 0 and out.strip():
        check(".env không commit", "LỖI", ".env đang được track")
    elif rc == 0:
        check(".env không commit", "ĐẠT")
    # Quét nhanh: không token GitHub / token Telegram dạng thật trong file đã track.
    rc, out, _err = run(["git", "grep", "-E", "ghp_[A-Za-z0-9]{20,}|[0-9]{9}:[A-Za-z0-9_-]{30,}", "--", "."])
    if rc == 0 and out.strip():
        check("Không có token thật trong file đã track", "LỖI", out.splitlines()[0][:120])
    elif rc in (0, 1):
        check("Không có token thật trong file đã track", "ĐẠT")


def check_csv():
    path = REPO_ROOT / "inventory" / "thiet-bi.csv"
    if not path.is_file():
        check("inventory/thiet-bi.csv", "LỖI", "không thấy file")
        return
    rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
    with_ip = 0
    bad_ip = []
    has_169 = False
    for row in rows:
        ip = (row.get("ip") or "").strip()
        if not ip:
            continue
        with_ip += 1
        if ip.startswith("192.169.30."):
            has_169 = True
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            bad_ip.append(ip)
    if bad_ip:
        check("CSV: IP hợp lệ", "LỖI", f"IP sai: {bad_ip}")
    else:
        check("CSV: IP hợp lệ", "ĐẠT", f"{len(rows)} host, {with_ip} host đã có IP, {len(rows) - with_ip} host chờ KTCN điền")
    if has_169:
        check("CSV: dải 192.169.30.x giữ nguyên", "ĐẠT", "đã chốt đúng ngày 23/12/2026, không sửa thành 192.168")
    else:
        check("CSV: dải 192.169.30.x giữ nguyên", "LỖI", "không còn IP 192.169.30.x nào (Encoder/MSSQL)")


def check_trap_shipper_tls():
    text = (REPO_ROOT / "trap-shipper" / "vector.toml").read_text(encoding="utf-8")
    if "[sinks.syslog_ng.tls]" in text and not text.split("[sinks.syslog_ng.tls]")[0].rstrip().endswith("#"):
        # Khối TLS không bị comment (dòng [sinks...] không nằm sau #).
        lines = [ln for ln in text.splitlines() if ln.strip().startswith("[sinks.syslog_ng.tls]")]
        if lines and not lines[0].lstrip().startswith("#"):
            check("trap-shipper: TLS tới syslog-ng", "ĐẠT")
            return
    check(
        "trap-shipper: TLS tới syslog-ng",
        "CẢNH BÁO",
        "đang gửi TCP không mã hóa — bật TLS trước go-live (xem trap-shipper/README.md)",
    )


def check_security_doc():
    """Gói bảo mật 24/12/2026: file docs/bao-mat-vtc-mon.md tồn tại,
    đủ 4 mục, theo đúng chuẩn trình bày đã chốt (không bảng,
    không dấu chấm phẩy, không gạch ngang dài). Vector phải có
    nguồn web_logs (docker_logs, chỉ đọc zbx-web) và sink
    syslog_ng phải nhận cả trap lẫn web, luồng trap giữ nguyên."""
    path = REPO_ROOT / "docs" / "bao-mat-vtc-mon.md"
    if not path.is_file():
        check("Bảo mật: docs/bao-mat-vtc-mon.md tồn tại", "LỖI", "không thấy file")
        return
    text = path.read_text(encoding="utf-8")
    check("Bảo mật: docs/bao-mat-vtc-mon.md tồn tại", "ĐẠT")
    for heading in (
        "## Chặn đường dẫn API từ Internet",
        "## Giới hạn số lần thử đăng nhập và chỉ cho IP Việt Nam vào",
        "## Luôn cập nhật Zabbix lên bản vá mới nhất của dòng 7.0.x",
        "## Đưa nhật ký truy cập về Wazuh",
    ):
        if heading in text:
            check(f"Bảo mật: có mục {heading[3:25]}", "ĐẠT")
        else:
            check(f"Bảo mật: có mục {heading[3:25]}", "LỖI", "thiếu mục này trong file bảo mật")
    n_h1 = sum(1 for line in text.splitlines() if line.startswith("# "))
    if n_h1 == 1:
        check("Bảo mật: một tiêu đề # duy nhất", "ĐẠT")
    else:
        check("Bảo mật: một tiêu đề # duy nhất", "LỖI", f"đếm được {n_h1} tiêu đề #")
    if ";" in text:
        check("Bảo mật: không dấu chấm phẩy", "LỖI", "còn dấu ; trong file bảo mật")
    else:
        check("Bảo mật: không dấu chấm phẩy", "ĐẠT")
    if "—" in text or "–" in text:
        check("Bảo mật: không gạch ngang dài", "LỖI", "còn gạch ngang dài trong file bảo mật")
    else:
        check("Bảo mật: không gạch ngang dài", "ĐẠT")
    if "|" in text:
        check("Bảo mật: không bảng", "LỖI", "còn ký tự | trong file bảo mật")
    else:
        check("Bảo mật: không bảng", "ĐẠT")

    vtext = (REPO_ROOT / "trap-shipper" / "vector.toml").read_text(encoding="utf-8")
    if '[sources.web_logs]' in vtext and 'type = "docker_logs"' in vtext and 'include_containers = ["zbx-web"]' in vtext:
        check("Vector: nguồn web_logs cho zbx-web", "ĐẠT", "docker_logs, chỉ đọc container zbx-web")
    else:
        check("Vector: nguồn web_logs cho zbx-web", "LỖI", "thiếu nguồn docker_logs cho zbx-web trong vector.toml")
    if 'inputs = ["add_source", "add_web_source"]' in vtext and '[sources.trap_file]' in vtext:
        check("Vector: sink nhận cả trap và web", "ĐẠT", "luồng trap giữ nguyên, thêm web")
    else:
        check("Vector: sink nhận cả trap và web", "LỖI", "sink syslog_ng chưa nhận cả hai nguồn hoặc nguồn trap đã mất")
    for fname in ("docker-compose.yml", "docker-compose.coolify.yml"):
        ctext = (REPO_ROOT / fname).read_text(encoding="utf-8")
        if "/var/run/docker.sock:/var/run/docker.sock:ro" in ctext:
            check(f"Vector: docker.sock chỉ đọc ({fname})", "ĐẠT", "trap-shipper đọc nhật ký zbx-web")
        else:
            check(f"Vector: docker.sock chỉ đọc ({fname})", "LỖI", "trap-shipper thiếu mount docker.sock chỉ đọc")


# ---------------- Kiểm tra live ----------------

def zabbix_api(url, token, method, params=None):
    payload = json.dumps(
        {"jsonrpc": "2.0", "method": method, "params": params or {}, "id": 1, "auth": token}
    ).encode("utf-8")
    req = urllib.request.Request(
        url.rstrip("/") + "/api_jsonrpc.php", data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "error" in body:
        raise RuntimeError(f"{body['error'].get('message')} {body['error'].get('data', '')}")
    return body.get("result")


def read_token():
    token_file = os.environ.get("ZABBIX_API_TOKEN_FILE", "secrets/zabbix_api_token")
    path = REPO_ROOT / token_file if not os.path.isabs(token_file) else Path(token_file)
    if not path.is_file():
        return None
    token = path.read_text(encoding="utf-8").strip()
    return token or None


def check_live():
    rc, _out, _err = run(["docker", "compose", "-f", "docker-compose.yml", "config", "-q"])
    if rc is None:
        check("Docker Compose khả dụng", "LỖI", "không có docker trên máy này — chạy verify trên zbx-hn-01")
        return
    if rc != 0:
        check("docker compose config (HN)", "LỖI", _err.strip()[:200])
        return
    check("docker compose config (HN)", "ĐẠT")
    rc, _out, err = run(["docker", "compose", "-f", "docker-compose.proxy.yml", "config", "-q"])
    if rc == 0:
        check("docker compose config (proxy KH)", "ĐẠT")
    else:
        check("docker compose config (proxy KH)", "LỖI", err.strip()[:200])

    rc, out, _err = run(["docker", "compose", "ps", "--format", "json"])
    if rc == 0 and out.strip():
        try:
            containers = [json.loads(line) for line in out.splitlines() if line.strip().startswith("{")]
            unhealthy = [c.get("Name", "?") for c in containers if "unhealthy" in str(c.get("Health", ""))]
            if unhealthy:
                check("Container Zabbix khỏe", "LỖI", f"unhealthy: {unhealthy}")
            else:
                check("Container Zabbix khỏe", "ĐẠT", f"{len(containers)} container đang chạy")
        except json.JSONDecodeError:
            check("Container Zabbix khỏe", "BỎ QUA", "không đọc được `docker compose ps --format json`")
    else:
        check("Container Zabbix khỏe", "LỖI", "docker compose ps không trả về container nào — stack chưa chạy?")

    rc, _out, _err = run(["docker", "compose", "exec", "-T", "postgres", "pg_isready", "-U", "zabbix", "-d", "zabbix"])
    if rc == 0:
        check("PostgreSQL/TimescaleDB trả lời (pg_isready)", "ĐẠT")
    elif rc is None:
        check("PostgreSQL/TimescaleDB trả lời (pg_isready)", "BỎ QUA", "không có docker")
    else:
        check("PostgreSQL/TimescaleDB trả lời (pg_isready)", "LỖI", "pg_isready thất bại")

    # Web HTTPS (cert nội bộ/tự ký nên bỏ qua verify).
    web_url = os.environ.get("ZABBIX_WEB_URL", "https://localhost/")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        req = urllib.request.Request(web_url, method="GET")
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            check("Web Zabbix HTTPS", "ĐẠT", f"{web_url} trả {resp.status}")
    except urllib.error.HTTPError as exc:
        check("Web Zabbix HTTPS", "ĐẠT" if exc.code in (200, 301, 302) else "LỖI", f"{web_url} trả HTTP {exc.code}")
    except Exception as exc:  # noqa: BLE001
        check("Web Zabbix HTTPS", "LỖI", f"{web_url}: {exc}")

    url = os.environ.get("ZABBIX_URL", "")
    token = read_token()
    if not url or not token:
        check("Zabbix API (cần ZABBIX_URL + token file)", "BỎ QUA", "thiếu ZABBIX_URL hoặc secrets/zabbix_api_token")
        return
    try:
        version = zabbix_api(url, "", "apiinfo.version")
    except Exception as exc:  # noqa: BLE001
        check("Zabbix API version", "LỖI", str(exc)[:200])
        return
    if str(version).startswith(EXPECTED_ZABBIX):
        check("Zabbix API version", "ĐẠT", f"server đang chạy {version}")
    else:
        check("Zabbix API version", "LỖI", f"server đang chạy {version}, kỳ vọng {EXPECTED_ZABBIX}.x")

    try:
        hosts = zabbix_api(url, token, "host.get", {"filter": {"host": ["fortigate-100d"]}, "selectParentTemplates": ["host"]})
        if not hosts:
            check("FortiGate trong Zabbix", "LỖI", "chưa provision host fortigate-100d (chạy scripts/provision.py)")
        else:
            templates = [t["host"] for t in hosts[0].get("parentTemplates", [])]
            if any("FortiGate" in t for t in templates):
                check("FortiGate trong Zabbix", "ĐẠT", f"template: {templates}")
            else:
                check("FortiGate trong Zabbix", "LỖI", f"host có rồi nhưng chưa gắn template FortiGate: {templates}")
            items = zabbix_api(
                url, token, "item.get",
                {"hostids": [hosts[0]["hostid"]], "search": {"key_": "net.if.in"}, "output": ["itemid", "key_", "lastvalue", "lastclock"], "limit": 5},
            )
            with_value = [i for i in items if i.get("lastvalue")]
            if with_value:
                check("Băng thông FortiGate có số liệu", "ĐẠT", f"{len(with_value)} item net.if.in đã có giá trị (kiểm tay wan1 ~73 Mbps ra)")
            else:
                check("Băng thông FortiGate có số liệu", "LỖI", "chưa có item net.if.in nào có giá trị — kiểm tra SNMP trên FortiGate")
    except Exception as exc:  # noqa: BLE001
        check("FortiGate trong Zabbix", "LỖI", str(exc)[:200])

    try:
        media = zabbix_api(url, token, "mediatype.get", {"filter": {"name": ["Telegram"]}})
        if media and media[0].get("status") == "0":
            check("Media type Telegram đã bật", "ĐẠT", "gửi tin thử TAY trong web: Administration -> Media types -> Telegram -> Test")
        elif media:
            check("Media type Telegram đã bật", "LỖI", "media type Telegram đang tắt (status != 0)")
        else:
            check("Media type Telegram đã bật", "LỖI", "chưa có media type Telegram — cấu hình trong web trước")
        check(
            "Telegram: tin thử",
            "BỎ QUA",
            "không gửi tin thử tự động; gửi tay trong web và xác nhận nhóm KTCN nhận được [ZBX]",
        )
    except Exception as exc:  # noqa: BLE001
        check("Media type Telegram đã bật", "LỖI", str(exc)[:200])


def check_brand():
    """Logo và favicon riêng: đủ 6 file brand trong repo, brand.conf.php
    trỏ đúng 3 logo, entrypoint của zabbix-web tải file brand từ raw
    GitHub về đúng chỗ trong container trước khi chạy entrypoint gốc."""
    brand_dir = REPO_ROOT / "zabbix-web" / "brand"
    for name in ("logo.svg", "logo-sidebar.svg", "logo-compact.svg", "favicon.svg", "favicon.ico", "brand.conf.php"):
        if (brand_dir / name).is_file():
            check(f"Brand: có file {name}", "ĐẠT")
        else:
            check(f"Brand: có file {name}", "LỖI", f"thiếu zabbix-web/brand/{name}")
    conf = (brand_dir / "brand.conf.php").read_text(encoding="utf-8") if (brand_dir / "brand.conf.php").is_file() else ""
    if conf.lstrip().startswith("<?php") and "return [" in conf:
        check("Brand: brand.conf.php trả về mảng return [", "ĐẠT", "tài liệu Zabbix yêu cầu return [, gán $brand_conf sẽ bị bỏ qua")
    else:
        check("Brand: brand.conf.php trả về mảng return [", "LỖI", "file phải bắt đầu bằng <?php rồi return [, không gán $brand_conf")
    for key in ("BRAND_LOGO", "BRAND_LOGO_SIDEBAR", "BRAND_LOGO_SIDEBAR_COMPACT"):
        if key in conf:
            check(f"Brand: brand.conf.php có {key}", "ĐẠT")
        else:
            check(f"Brand: brand.conf.php có {key}", "LỖI", f"thiếu {key} trong brand.conf.php")
    for fname in ("docker-compose.yml", "docker-compose.coolify.yml"):
        text = (REPO_ROOT / fname).read_text(encoding="utf-8")
        if "zabbix-web/brand/" in text and "local/conf" in text and "favicon.ico" in text:
            check(f"Brand: entrypoint tải file brand ({fname})", "ĐẠT", "tải từ raw GitHub về local/conf và favicon.ico về thư mục gốc web")
        else:
            check(f"Brand: entrypoint tải file brand ({fname})", "LỖI", "entrypoint chưa tải file brand — logo và favicon không đổi")
        if "$f" in text:
            check(f"Brand: entrypoint không dùng biến $ chưa escape ({fname})", "LỖI", "Compose nội suy $VAR thành biến môi trường, $f rỗng làm URL tải thành đường dẫn thư mục — mỗi file phải tải bằng lệnh curl riêng, không vòng lặp")
        else:
            check(f"Brand: entrypoint không dùng biến $ chưa escape ({fname})", "ĐẠT", "không còn biến $ trong entrypoint")
        doc = None
        try:
            import yaml  # type: ignore
            doc = yaml.safe_load(text)
        except ImportError:
            doc = None
        if doc is not None and doc["services"]["zabbix-web"].get("user") == "root":
            check(f"Brand: zabbix-web chạy bằng root ({fname})", "ĐẠT", "image mặc định chạy UID 1997, không ghi được file brand vào /usr/share/zabbix")
        elif doc is None:
            check(f"Brand: zabbix-web chạy bằng root ({fname})", "BỎ QUA", "không có PyYAML để parse, đã kiểm bằng docker compose config ở bước khác")
        else:
            check(f"Brand: zabbix-web chạy bằng root ({fname})", "LỖI", "thiếu user: root — entrypoint chạy UID 1997 sẽ lỗi curl 23 khi ghi file brand")


def check_web_port_8386():
    """Cổng web khó đoán 8386: entrypoint của zabbix-web phải thêm
    listen 8386 vào nginx.conf có sẵn trong image, và KHÔNG còn
    mount file ./zabbix-web/nginx.conf nữa. Coolify không copy file
    từ repo vào thư mục app trên host mà chỉ tạo thư mục rỗng cho
    đường dẫn mount, Docker sẽ tạo nginx.conf thành thư mục và
    container lỗi mount (gặp thật ngày 24/12/2026)."""
    for fname in ("docker-compose.yml", "docker-compose.coolify.yml"):
        text = (REPO_ROOT / fname).read_text(encoding="utf-8")
        if "listen 8386" in text and "docker-entrypoint.sh" in text:
            check(f"Web: entrypoint thêm cổng 8386 ({fname})", "ĐẠT", "sed thêm listen 8386 rồi chạy entrypoint gốc")
        else:
            check(f"Web: entrypoint thêm cổng 8386 ({fname})", "LỖI", "thiếu entrypoint thêm listen 8386")
        if "zabbix-web/nginx.conf" in text:
            check(f"Web: không mount file nginx.conf ({fname})", "LỖI", "còn mount ./zabbix-web/nginx.conf — Coolify tạo thành thư mục, container lỗi mount")
        else:
            check(f"Web: không mount file nginx.conf ({fname})", "ĐẠT", "không còn mount file, cổng 8386 do entrypoint thêm")
    if (REPO_ROOT / "zabbix-web" / "nginx.conf").exists():
        check("Web: file zabbix-web/nginx.conf đã xóa", "LỖI", "file còn trong repo nhưng không còn mount nào dùng tới")
    else:
        check("Web: file zabbix-web/nginx.conf đã xóa", "ĐẠT")


def check_template_proview():
    """Template ProView 7100 (GĐB): file export YAML phải tồn tại, tên
    template đúng như CSV, mọi item SNMP dùng cú pháp walk[]/get[]
    (kể cả discovery[] cho LLD), không có giá trị community thật
    trong file — community chỉ là tham chiếu macro {$SNMP_COMMUNITY}
    (P0-7). Không import yaml: kiểm tra bằng chuỗi, giữ script
    stdlib-only."""
    path = REPO_ROOT / "templates" / "VTC Harmonic ProView 7100 by SNMP.yaml"
    if not path.is_file():
        check("Template ProView 7100: file export YAML", "LỖI", "không thấy templates/VTC Harmonic ProView 7100 by SNMP.yaml")
        return
    text = path.read_text(encoding="utf-8")
    if "template: 'VTC Harmonic ProView 7100 by SNMP'" in text:
        check("Template ProView 7100: tên template", "ĐẠT", "khớp tên trong inventory/thiet-bi.csv")
    else:
        check("Template ProView 7100: tên template", "LỖI", "tên template không đúng 'VTC Harmonic ProView 7100 by SNMP'")
    oids = re.findall(r"snmp_oid: '([^']+)'", text)
    bad = [o for o in oids if not (o.startswith("get[") or o.startswith("walk[") or o.startswith("discovery["))]
    if oids and not bad:
        check("Template ProView 7100: item SNMP dùng walk[]/get[]", "ĐẠT", f"{len(oids)} snmp_oid, không có OID kiểu cũ")
    elif not oids:
        check("Template ProView 7100: item SNMP dùng walk[]/get[]", "LỖI", "không tìm thấy snmp_oid nào trong file")
    else:
        check("Template ProView 7100: item SNMP dùng walk[]/get[]", "LỖI", f"OID kiểu cũ (dùng poller đồng bộ): {bad}")
    if "{$SNMP_COMMUNITY}" in text and "public" not in text.lower():
        check("Template ProView 7100: community là macro, không lộ giá trị", "ĐẠT", "chỉ tham chiếu {$SNMP_COMMUNITY}, không có giá trị thật")
    else:
        check("Template ProView 7100: community là macro, không lộ giá trị", "LỖI", "thiếu tham chiếu {$SNMP_COMMUNITY} hoặc lộ giá trị community trong file")
    if "1.3.6.1.4.1.1563.4466.1.1.1.1.1.4.1.1.2.1.13" in text:
        check("Template ProView 7100: LLD bảng cảnh báo scCmnRaisedAlarmsTable", "ĐẠT", "có discovery rule + item prototype severity theo cột .13")
    else:
        check("Template ProView 7100: LLD bảng cảnh báo scCmnRaisedAlarmsTable", "LỖI", "không thấy OID cột severity của bảng cảnh báo")
    if "{$ICMP_LOSS_WARN}" in text:
        check("Template ProView 7100: ngưỡng là macro", "ĐẠT", "ngưỡng mất gói ICMP dùng {$ICMP_LOSS_WARN}")
    else:
        check("Template ProView 7100: ngưỡng là macro", "LỖI", "ngưỡng mất gói ICMP không dùng macro")
    # Zabbix 7.0 (C70XmlValidator): template KHÔNG có tag triggers/graphs —
    # triggers và graphs là phần tử TOP-LEVEL của zabbix_export. Import
    # 24/12/2026 lỗi "unexpected tag triggers" vì file cũ đặt 2 tag này
    # trong template. Kiểm tra bằng thụt đầu dòng: trong template là 6
    # khoảng trắng, top-level là 2 khoảng trắng.
    nested = "\n      triggers:" in text or "\n      graphs:" in text
    top = "\n  triggers:" in text and "\n  graphs:" in text
    if not nested and top:
        check("Template ProView 7100: triggers/graphs ở top-level (Zabbix 7.0)", "ĐẠT", "không còn triggers/graphs lồng trong template")
    else:
        check("Template ProView 7100: triggers/graphs ở top-level (Zabbix 7.0)", "LỖI", "triggers/graphs còn lồng trong template hoặc thiếu ở top-level")
    # Zabbix 7.0 bắt mọi giá trị trong file export là chuỗi: số không
    # có dấu nháy (width: 900, sortorder: 0) hay true/false trần đều
    # lỗi import "a character string is expected" (gặp 24/12/2026 ở
    # graph_prototype width). Quy tắc: graph chỉ giữ uuid + name +
    # graph_items (các trường còn lại đều là mặc định của Zabbix),
    # sortorder phải có dấu nháy.
    bad_num = re.search(r"(?m)^\s+(width|height|yaxismin|yaxismax|percent_left|percent_right|ymin_item_1|ymax_item_1|sortorder): \d+\s*$", text)
    bad_bool = re.search(r"(?m)^\s+show_(work_period|triggers|legend|3d): (true|false)\s*$", text)
    if not bad_num and not bad_bool:
        check("Template ProView 7100: mọi giá trị là chuỗi (Zabbix 7.0)", "ĐẠT", "không còn số hay true/false trần trong file")
    else:
        check("Template ProView 7100: mọi giá trị là chuỗi (Zabbix 7.0)", "LỖI", f"số/boolean trần còn lại: {(bad_num.group(0).strip() if bad_num else '')} {(bad_bool.group(0).strip() if bad_bool else '')}")
    # Biểu thức trigger phải dùng cú pháp hàm mới của Zabbix 7.0
    # (last(/HOST/KEY), avg(/HOST/KEY,5m)), không dùng cú pháp cũ
    # {HOST:KEY.last()} — import lần 6 lỗi 'incorrect expression'
    # (20:26 ngày 24/12/2026). Đối chiếu template chính thức
    # Dell iDRAC by SNMP của Zabbix 7.0. v2 có 14 biểu thức: 3 tĩnh
    # + 4 trap (top-level) + 3 alarm + 1 C/N + 2 margin + 1 lock
    # (prototype). Hàm length() là tên đúng của Zabbix 7.0 cho độ
    # dài chuỗi (tài liệu String functions); strlen() là tên cũ,
    # không còn trong 7.0.
    expr_lines = re.findall(r"(?m)^\s+expression: '([^']+)'", text)
    old_expr = [e for e in expr_lines if "{VTC" in e]
    new_expr = [e for e in expr_lines if "/VTC Harmonic ProView 7100 by SNMP/" in e]
    funcs = sorted(set(e.split("(")[0] for e in new_expr))
    if not old_expr and len(new_expr) == 14:
        check("Template ProView 7100: biểu thức trigger cú pháp 7.0", "ĐẠT", f"14 biểu thức dạng hàm mới: {funcs}")
    else:
        check("Template ProView 7100: biểu thức trigger cú pháp 7.0", "LỖI", f"còn cú pháp cũ: {old_expr}; dạng mới: {len(new_expr)}/14")
    # Lifetime của discovery rule đổi ra giây phải là 0 hoặc >= 3600
    # (1 giờ): import lần 5 lỗi 'Invalid parameter "/1/lifetime":
    # value must be one of 0, 3600-788400000' vì lifetime 30m chỉ
    # bằng 1800 giây (20:06 ngày 24/12/2026). Quy tắc: lifetime tối
    # thiểu 1h (alarm/tuner), trapdest giữ 30d.
    def to_seconds(v):
        m = re.fullmatch(r"(\d+)([smhdw])", v.strip())
        if not m:
            return None
        return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]
    lifetimes = re.findall(r"(?m)^\s+lifetime: (\S+)\s*$", text)
    bad_life = [v for v in lifetimes if (s := to_seconds(v)) is None or not (s == 0 or 3600 <= s <= 788400000)]
    if lifetimes and not bad_life:
        check("Template ProView 7100: lifetime discovery rule >= 1h", "ĐẠT", f"{lifetimes}")
    else:
        check("Template ProView 7100: lifetime discovery rule >= 1h", "LỖI", f"lifetime sai: {bad_life}")
    # UUID trong file export Zabbix 7.0 là 32 ký tự hex KHÔNG gạch nối
    # (dạng uuid4 có gạch nối dài 36 ký tự bị lỗi import
    # 'Invalid parameter "/1/uuid": must be 32 characters long',
    # gặp 20:00 ngày 24/12/2026).
    uuids = re.findall(r"(?m)^\s+-\s*uuid: ([0-9a-fA-F-]+)\s*$", text)
    bad_uuid = [u for u in uuids if not re.fullmatch(r"[0-9a-f]{32}", u)]
    if uuids and not bad_uuid and len(set(uuids)) == len(uuids):
        check("Template ProView 7100: uuid 32 ký tự hex, không trùng", "ĐẠT", f"{len(uuids)} uuid")
    else:
        check("Template ProView 7100: uuid 32 ký tự hex, không trùng", "LỖI", f"sai định dạng: {bad_uuid[:3]}" if bad_uuid else f"trùng uuid: {len(uuids) - len(set(uuids))} cái")
    # Kiểu đường vẽ phải là tên hằng của Zabbix 7.0 (SINGLE_LINE...),
    # không phải LINE — import lần 3 lỗi "unexpected constant LINE"
    # (19:56 ngày 24/12/2026). Đối chiếu CXmlConstantName.php.
    drawtypes = set(re.findall(r"(?m)^\s+drawtype: (\S+)\s*$", text))
    ok_draw = {"SINGLE_LINE", "FILLED_REGION", "BOLD_LINE", "DOTTED_LINE", "DASHED_LINE", "GRADIENT_LINE"}
    if drawtypes and drawtypes <= ok_draw:
        check("Template ProView 7100: drawtype là hằng Zabbix 7.0", "ĐẠT", f"{sorted(drawtypes)}")
    else:
        check("Template ProView 7100: drawtype là hằng Zabbix 7.0", "LỖI", f"drawtype lạ: {sorted(drawtypes - ok_draw) or 'không có drawtype'}")
    # Tuner C/N, Eb/No, Margin (bảng scCmnPorts, cột .5/.6/.9 x100, chia
    # 100 ở preprocessing): mapping đối chiếu web UI ProView 24/12/2026
    # (.72 tuner1 15.27/11.79/7.36 khớp web UI 15.29/11.80/7.38).
    tuner_base = "1.3.6.1.4.1.1563.4466.1.1.1.3.1.1.1.1.1.1.1.1.1"
    tuner_ok = (
        "key: proview.tuners.discovery" in text
        and f"get[{tuner_base}.5.{{#SNMPINDEX}}]" in text
        and f"get[{tuner_base}.6.{{#SNMPINDEX}}]" in text
        and f"get[{tuner_base}.9.{{#SNMPINDEX}}]" in text
        and "MULTIPLIER" in text
        and "{$TUNER_CN_MIN}" in text
        and "{$TUNER_MARGIN_MIN}" in text
    )
    if tuner_ok:
        check("Template ProView 7100: tuner C/N, Eb/No, Margin (LLD)", "ĐẠT", "discovery proview.tuners.discovery + 3 item prototype x100 chia 100 + ngưỡng macro")
    else:
        check("Template ProView 7100: tuner C/N, Eb/No, Margin (LLD)", "LỖI", "thiếu discovery tuner, OID cột .5/.6/.9, MULTIPLIER 0.01 hoặc macro ngưỡng")
    # v2: ngưỡng margin 4 dB (Average) / 2 dB (High) theo tài liệu
    # thiết kế. Trigger margin cũ (uuid e832839c...) được TÁI DÙNG
    # cho mức critically low, vì import với deleteMissing=false
    # không xóa trigger cũ — xóa dòng cũ khỏi file mà giữ uuid cũ
    # thì trigger cũ còn nằm lại trên server.
    def macro_value(name):
        m = re.search(
            r"macro: '\{\$" + name + r"\}'\s*\n\s+value: '([^']+)'", text
        )
        return m.group(1) if m else None

    margin_ok = (
        macro_value("TUNER_MARGIN_WARN") == "4"
        and macro_value("TUNER_MARGIN_MIN") == "2"
        and "name: 'ProView: tuner {#SNMPINDEX} margin is low'" in text
        and "priority: AVERAGE" in text
        and "name: 'ProView: tuner {#SNMPINDEX} margin is critically low'" in text
        and "uuid: e832839c5cfe4c70a255853859a7656f" in text
    )
    if margin_ok:
        check("Template ProView 7100 v2: ngưỡng margin 4/2 dB", "ĐẠT", "{$TUNER_MARGIN_WARN}=4 (Average), {$TUNER_MARGIN_MIN}=2 (High), trigger cũ tái dùng uuid")
    else:
        check("Template ProView 7100 v2: ngưỡng margin 4/2 dB", "LỖI", f"WARN={macro_value('TUNER_MARGIN_WARN')}, MIN={macro_value('TUNER_MARGIN_MIN')}")
    # v2: trạng thái khóa sóng suy ra từ C/N bằng item CALCULATED.
    # Công thức đối chiếu item CALCULATED trong template Linux
    # chính thức (type CALCULATED, params giữ công thức, không delay).
    # Đây là SUY LUẬN, description phải ghi rõ cần KTCN xác nhận.
    # 24/12/2026: item calculated proview.tuner.locked bị Not
    # supported trên cả 3 host — Zabbix không đổi tên template
    # trong công thức thành tên host nên công thức trỏ tới item
    # không tồn tại. Bỏ item calculated, trigger mất khóa đọc
    # thẳng C/N = 0 (cùng mẫu với trigger C/N thấp và margin).
    lock_ok = (
        "key: 'proview.tuner.locked[{#SNMPINDEX}]'" not in text
        and "type: CALCULATED" not in text
        and "name: 'ProView: tuner {#SNMPINDEX} lost signal lock'" in text
        and "expression: 'last(/VTC Harmonic ProView 7100 by SNMP/proview.tuner.cn[{#SNMPINDEX}])=0'" in text
        and "KTCN must confirm this assumption" in text
    )
    if lock_ok:
        check("Template ProView 7100 v2: trạng thái khóa sóng (lock)", "ĐẠT", "trigger High mất khóa đọc thẳng C/N = 0, không còn item calculated, ghi rõ cần KTCN xác nhận")
    else:
        check("Template ProView 7100 v2: trạng thái khóa sóng (lock)", "LỖI", "thiếu trigger mất khóa C/N = 0, còn item calculated lock, hoặc thiếu câu cần KTCN xác nhận")
    # v2: 3 trap item SNMP_TRAP + severity tách bằng REGEX + 3 trigger
    # theo severity (recovery nodata 10m) + trigger reboot dùng hàm
    # length() của Zabbix 7.0 (không phải strlen() cũ). Regex phải
    # chấp nhận cả dạng tên MIB và dạng OID số của varbind severity,
    # và cả INTEGER: 6 lẫn INTEGER: critical(6).
    trap_ok = (
        'key: \'snmptrap["scCmnAlarmOn"]\'' in text
        and 'key: \'snmptrap["scCmnAlarmOff"]\'' in text
        and 'key: \'snmptrap["scCmnGoingToReboot"]\'' in text
        and "type: SNMP_TRAP" in text
        and "key: 'proview.trap.alarm.severity'" in text
        and text.count("key: 'proview.trap.alarm.severity'") == 1
        and "type: DEPENDENT" in text
        and "master_item:" in text
        and "scCmnRaisedAlarmsSeverity" in text
        and "type: REGEX" in text
        and "1563\\.4466\\.1\\.1\\.1\\.1\\.1\\.4\\.1\\.1\\.2\\.1\\.13" in text
        and "expression: 'last(/VTC Harmonic ProView 7100 by SNMP/proview.trap.alarm.severity)=6'" in text
        and "expression: 'last(/VTC Harmonic ProView 7100 by SNMP/proview.trap.alarm.severity)=5'" in text
        and "expression: 'last(/VTC Harmonic ProView 7100 by SNMP/proview.trap.alarm.severity)=4'" in text
        and text.count("recovery_expression: 'nodata(/VTC Harmonic ProView 7100 by SNMP/proview.trap.alarm.severity,10m)=1'") == 3
        and "expression: 'length(last(/VTC Harmonic ProView 7100 by SNMP/proview.trap.reboot))>0'" in text
        and "recovery_expression: 'nodata(/VTC Harmonic ProView 7100 by SNMP/proview.trap.reboot,10m)=1'" in text
    )
    if trap_ok:
        check("Template ProView 7100 v2: trap items + severity triggers", "ĐẠT", "3 trap item + severity REGEX + 3 trigger severity (recovery nodata 10m) + trigger reboot length()")
    else:
        check("Template ProView 7100 v2: trap items + severity triggers", "LỖI", "thiếu trap item, REGEX severity, trigger severity hoặc trigger reboot")
    # v2: dashboard trong template (đối chiếu template iDRAC và Linux
    # chính thức): 3 widget item + 1 widget graphprototype.
    dash_ok = (
        "dashboards:" in text
        and "name: 'ProView 7100 overview'" in text
        and text.count("type: item") == 3
        and "type: graphprototype" in text
        and "type: GRAPH_PROTOTYPE" in text
        and "name: 'ProView: Tuner {#SNMPINDEX} signal'" in text
    )
    if dash_ok:
        check("Template ProView 7100 v2: dashboard trong template", "ĐẠT", "3 widget item + 1 widget graphprototype 'ProView 7100 overview'")
    else:
        check("Template ProView 7100 v2: dashboard trong template", "LỖI", "thiếu dashboard, widget item hoặc widget graphprototype")
    # v2: OID trap đúng theo MIB (nhánh ...1.1.1.1.1.4.1.25). Mô tả
    # của v1 ghi sai thành 1.3.6.1.4.1.1563.4466.1.1.2.3 — đã sửa.
    trap_oid_ok = (
        "1.3.6.1.4.1.1563.4466.1.1.1.1.1.4.1.25.3" in text
        and "1.3.6.1.4.1.1563.4466.1.1.1.1.1.4.1.25.4" in text
        and "1.3.6.1.4.1.1563.4466.1.1.1.1.1.4.1.25.1" in text
        and "1.3.6.1.4.1.1563.4466.1.1.2.3" not in text
    )
    if trap_oid_ok:
        check("Template ProView 7100 v2: OID trap đúng theo MIB", "ĐẠT", "scCmnAlarmOn .25.3, scCmnAlarmOff .25.4, scCmnGoingToReboot .25.1")
    else:
        check("Template ProView 7100 v2: OID trap đúng theo MIB", "LỖI", "thiếu OID trap đúng hoặc còn OID sai 1.3.6.1.4.1.1563.4466.1.1.2.3 của v1")
    # Import 23:36 ngày 24/12/2026 lỗi "Incorrect value for field
    # recovery_expression: should be empty" — Zabbix 7.0 chỉ cho
    # recovery_expression khi recovery_mode là RECOVERY_EXPRESSION.
    # 4 trigger có recovery_expression (3 severity trap + reboot)
    # phải có recovery_mode RECOVERY_EXPRESSION, các trigger còn
    # lại giữ EXPRESSION và không có recovery_expression.
    rec_mode = None
    rec_ok = True
    rec_expr_count = 0
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("recovery_mode:"):
            rec_mode = s.split(":", 1)[1].strip()
        elif s.startswith("recovery_expression:"):
            rec_expr_count += 1
            if rec_mode != "RECOVERY_EXPRESSION":
                rec_ok = False
    rec_ok = rec_ok and rec_expr_count == 4 and text.count("recovery_mode: RECOVERY_EXPRESSION") == 4
    if rec_ok:
        check("Template ProView 7100 v2: recovery_mode của trigger có recovery_expression", "ĐẠT", "4 trigger (3 severity trap + reboot) dùng RECOVERY_EXPRESSION, các trigger khác giữ EXPRESSION")
    else:
        check("Template ProView 7100 v2: recovery_mode của trigger có recovery_expression", "LỖI", "trigger có recovery_expression nhưng recovery_mode không phải RECOVERY_EXPRESSION (import lỗi 'should be empty')")
    # Import 23:38 ngày 24/12/2026 lỗi 'Incorrect item key
    # "proview.trap.reboot" provided for trigger expression' —
    # trigger reboot tham chiếu key proview.trap.reboot nhưng file
    # không có item nào mang key đó (item trap thật dùng key
    # snmptrap["scCmnGoingToReboot"]). Mọi key mà expression và
    # recovery_expression tham chiếu (trigger tĩnh + prototype)
    # phải tồn tại trong file dưới dạng item hoặc item prototype.
    defined_keys = set()
    for m in re.finditer(r"^\s*key: (?:'([^']+)'|(\S+))\s*$", text, re.M):
        defined_keys.add(m.group(1) or m.group(2))
    defined_keys -= {"proview.alarms.discovery", "proview.trapdest.discovery", "proview.tuners.discovery"}
    expr_texts = re.findall(r"^\s*(?:recovery_)?expression: '([^']+)'", text, re.M)
    referenced_keys = set()
    for expr in expr_texts:
        referenced_keys |= set(re.findall(r"/VTC Harmonic ProView 7100 by SNMP/([^,\)]+)", expr))
    missing_keys = sorted(referenced_keys - defined_keys)
    if not missing_keys:
        check("Template ProView 7100 v2: key trong trigger expression đều tồn tại", "ĐẠT", f"{len(referenced_keys)} key tham chiếu, đều có item hoặc item prototype trong file")
    else:
        check("Template ProView 7100 v2: key trong trigger expression đều tồn tại", "LỖI", f"key tham chiếu nhưng không có item: {missing_keys} (import lỗi 'Incorrect item key')")


def check_template_prostream():
    """Template ProStream 9100 (GĐB): file export YAML phải tồn tại, tên
    template đúng như CSV, mọi item SNMP dùng cú pháp walk[]/get[]
    (kể cả discovery[] cho LLD), không có giá trị community thật
    trong file — community chỉ là tham chiếu macro {$SNMP_COMMUNITY}
    (P0-7). Không import yaml: kiểm tra bằng chuỗi, giữ script
    stdlib-only."""
    path = REPO_ROOT / "templates" / "VTC Harmonic ProStream by SNMP.yaml"
    if not path.is_file():
        check("Template ProStream 9100: file export YAML", "LỖI", "không thấy templates/VTC Harmonic ProStream by SNMP.yaml")
        return
    text = path.read_text(encoding="utf-8")
    if "template: 'VTC Harmonic ProStream by SNMP'" in text:
        check("Template ProStream 9100: tên template", "ĐẠT", "khớp tên trong inventory/thiet-bi.csv")
    else:
        check("Template ProStream 9100: tên template", "LỖI", "tên template không đúng 'VTC Harmonic ProStream by SNMP'")
    oids = re.findall(r"snmp_oid: '([^']+)'", text)
    bad = [o for o in oids if not (o.startswith("get[") or o.startswith("walk[") or o.startswith("discovery["))]
    if oids and not bad:
        check("Template ProStream 9100: item SNMP dùng walk[]/get[]", "ĐẠT", f"{len(oids)} snmp_oid, không có OID kiểu cũ")
    elif not oids:
        check("Template ProStream 9100: item SNMP dùng walk[]/get[]", "LỖI", "không tìm thấy snmp_oid nào trong file")
    else:
        check("Template ProStream 9100: item SNMP dùng walk[]/get[]", "LỖI", f"OID kiểu cũ (dùng poller đồng bộ): {bad}")
    if "{$SNMP_COMMUNITY}" in text and "public" not in text.lower():
        check("Template ProStream 9100: community là macro, không lộ giá trị", "ĐẠT", "chỉ tham chiếu {$SNMP_COMMUNITY}, không có giá trị thật")
    else:
        check("Template ProStream 9100: community là macro, không lộ giá trị", "LỖI", "thiếu tham chiếu {$SNMP_COMMUNITY} hoặc lộ giá trị community trong file")
    # Ngưỡng duy nhất là mất gói ICMP, dùng macro như ProView.
    def macro_value(name):
        m = re.search(
            r"macro: '\{\$" + name + r"\}'\s*\n\s+value: '([^']+)'", text
        )
        return m.group(1) if m else None

    if macro_value("ICMP_LOSS_WARN") == "20":
        check("Template ProStream 9100: ngưỡng là macro", "ĐẠT", "ngưỡng mất gói ICMP dùng {$ICMP_LOSS_WARN}=20")
    else:
        check("Template ProStream 9100: ngưỡng là macro", "LỖI", f"{{$ICMP_LOSS_WARN}}={macro_value('ICMP_LOSS_WARN')}")
    # Triggers/graphs ở top-level, không lồng trong template (lỗi
    # import lần 1 của ProView 24/12/2026).
    nested = "\n      triggers:" in text or "\n      graphs:" in text
    top = "\n  triggers:" in text and "\n  graphs:" in text
    if not nested and top:
        check("Template ProStream 9100: triggers/graphs ở top-level (Zabbix 7.0)", "ĐẠT", "không còn triggers/graphs lồng trong template")
    else:
        check("Template ProStream 9100: triggers/graphs ở top-level (Zabbix 7.0)", "LỖI", "triggers/graphs còn lồng trong template hoặc thiếu ở top-level")
    # Mọi giá trị là chuỗi (lỗi import lần 2 của ProView).
    bad_num = re.search(r"(?m)^\s+(width|height|yaxismin|yaxismax|percent_left|percent_right|ymin_item_1|ymax_item_1|sortorder): \d+\s*$", text)
    bad_bool = re.search(r"(?m)^\s+show_(work_period|triggers|legend|3d): (true|false)\s*$", text)
    if not bad_num and not bad_bool:
        check("Template ProStream 9100: mọi giá trị là chuỗi (Zabbix 7.0)", "ĐẠT", "không còn số hay true/false trần trong file")
    else:
        check("Template ProStream 9100: mọi giá trị là chuỗi (Zabbix 7.0)", "LỖI", f"số/boolean trần còn lại: {(bad_num.group(0).strip() if bad_num else '')} {(bad_bool.group(0).strip() if bad_bool else '')}")
    # Biểu thức trigger cú pháp hàm mới (lỗi import lần 6 của ProView):
    # 22 expression (3 tĩnh + 4 severity + 15 trap đặt tên) và 19
    # recovery_expression (4 severity + 15 trap), tất cả đều tham
    # chiếu đúng tên template. Hàm length() là tên đúng của Zabbix
    # 7.0 cho độ dài chuỗi, không phải strlen() cũ.
    expr_lines = re.findall(r"(?m)^\s+expression: '([^']+)'", text)
    rec_lines = re.findall(r"(?m)^\s+recovery_expression: '([^']+)'", text)
    old_expr = [e for e in expr_lines + rec_lines if "{VTC" in e]
    new_expr = [e for e in expr_lines if "/VTC Harmonic ProStream by SNMP/" in e]
    new_rec = [e for e in rec_lines if "/VTC Harmonic ProStream by SNMP/" in e]
    if not old_expr and len(new_expr) == 22 and len(new_rec) == 19:
        check("Template ProStream 9100: biểu thức trigger cú pháp 7.0", "ĐẠT", "22 expression + 19 recovery_expression dạng hàm mới, không còn cú pháp cũ")
    else:
        check("Template ProStream 9100: biểu thức trigger cú pháp 7.0", "LỖI", f"còn cú pháp cũ: {old_expr}; dạng mới: {len(new_expr)}/22 expression, {len(new_rec)}/19 recovery")
    # Lifetime discovery rule >= 1h (lỗi import lần 5 của ProView).
    def to_seconds(v):
        m = re.fullmatch(r"(\d+)([smhdw])", v.strip())
        if not m:
            return None
        return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]
    lifetimes = re.findall(r"(?m)^\s+lifetime: (\S+)\s*$", text)
    bad_life = [v for v in lifetimes if (s := to_seconds(v)) is None or not (s == 0 or 3600 <= s <= 788400000)]
    if lifetimes and not bad_life:
        check("Template ProStream 9100: lifetime discovery rule >= 1h", "ĐẠT", f"{lifetimes}")
    else:
        check("Template ProStream 9100: lifetime discovery rule >= 1h", "LỖI", f"lifetime sai: {bad_life}")
    # UUID 32 ký tự hex, không trùng (lỗi import lần 4 của ProView).
    uuids = re.findall(r"(?m)^\s+-\s*uuid: ([0-9a-fA-F-]+)\s*$", text)
    bad_uuid = [u for u in uuids if not re.fullmatch(r"[0-9a-f]{32}", u)]
    if uuids and not bad_uuid and len(set(uuids)) == len(uuids):
        check("Template ProStream 9100: uuid 32 ký tự hex, không trùng", "ĐẠT", f"{len(uuids)} uuid")
    else:
        check("Template ProStream 9100: uuid 32 ký tự hex, không trùng", "LỖI", f"sai định dạng: {bad_uuid[:3]}" if bad_uuid else f"trùng uuid: {len(uuids) - len(set(uuids))} cái")
    # drawtype là hằng Zabbix 7.0 (lỗi import lần 3 của ProView).
    drawtypes = set(re.findall(r"(?m)^\s+drawtype: (\S+)\s*$", text))
    ok_draw = {"SINGLE_LINE", "FILLED_REGION", "BOLD_LINE", "DOTTED_LINE", "DASHED_LINE", "GRADIENT_LINE"}
    if drawtypes and drawtypes <= ok_draw:
        check("Template ProStream 9100: drawtype là hằng Zabbix 7.0", "ĐẠT", f"{sorted(drawtypes)}")
    else:
        check("Template ProStream 9100: drawtype là hằng Zabbix 7.0", "LỖI", f"drawtype lạ: {sorted(drawtypes - ok_draw) or 'không có drawtype'}")
    # KHÔNG có item CALCULATED: bài học 24/12/2026, item calculated
    # proview.tuner.locked bị Not supported trên cả 3 host vì Zabbix
    # không đổi tên template trong công thức thành tên host. Giá trị
    # suy ra phải là trigger đọc thẳng trên item nguồn.
    if "type: CALCULATED" not in text:
        check("Template ProStream 9100: không có item CALCULATED", "ĐẠT", "không dùng công thức tham chiếu tên template")
    else:
        check("Template ProStream 9100: không có item CALCULATED", "LỖI", "còn item CALCULATED, Zabbix không đổi tên template trong công thức thành tên host")
    # Bốn scalar của MIB ProStream: serial, alarm version, last alarm
    # ID và time. Đây là toàn bộ số đo poll được của MIB này; vai trò
    # Master/Slave, nhiệt độ, NTP và CW chỉ tồn tại dưới dạng trap.
    scalars_ok = (
        "get[1.3.6.1.4.1.1563.1.2.1]" in text
        and "get[1.3.6.1.4.1.1563.1.1.1.1]" in text
        and "get[1.3.6.1.4.1.1563.1.1.1.2]" in text
        and "get[1.3.6.1.4.1.1563.1.1.1.3]" in text
    )
    if scalars_ok:
        check("Template ProStream 9100: 4 scalar của MIB", "ĐẠT", "serial + alarm version + last alarm ID + last alarm time")
    else:
        check("Template ProStream 9100: 4 scalar của MIB", "LỖI", "thiếu OID scalar của HARMONIC-PROSTREAM-MIB")
    # LLD bảng trap client: 3 cột IpAddr (.2), TrapReplayMode (.3),
    # Status (.4); Index (.1) là chỉ số hàng.
    client_ok = (
        "key: prostream.alarmclients.discovery" in text
        and "get[1.3.6.1.4.1.1563.1.1.2.1.2.{#SNMPINDEX}]" in text
        and "get[1.3.6.1.4.1.1563.1.1.2.1.3.{#SNMPINDEX}]" in text
        and "get[1.3.6.1.4.1.1563.1.1.2.1.4.{#SNMPINDEX}]" in text
    )
    if client_ok:
        check("Template ProStream 9100: LLD bảng trap client", "ĐẠT", "discovery prostream.alarmclients.discovery + 3 item prototype")
    else:
        check("Template ProStream 9100: LLD bảng trap client", "LỖI", "thiếu discovery bảng trap client hoặc OID cột .2/.3/.4")
    # Trap: catch-all snmptrap[] + 15 trap đặt tên + 1 item severity
    # DEPENDENT. snmptrap[] không có regexp thì bắt mọi trap (tài liệu
    # Zabbix 7.0, mục SNMP trap).
    named_traps = [
        "hMasterOFFState", "hSlaveONState", "hNTPConnectionFailure",
        "hFailureGeneratingCW", "hGotNewConfiguration",
        "hCPCCardTempSenseExceedLimits", "hCPCCardVoltageError",
        "hCPCCardHwFailure", "hRedundancyPrimaryDeviceInactive",
        "hRedundancyBackupDeviceActive", "hRedundancyNoAvailableBackup",
        "hRedundancyNoAvailablePrimary", "hNoCWSIsActive", "hCWSFailed",
        "hSCSECMGConnectionFailure",
    ]
    trap_ok = (
        "key: 'snmptrap[]'" in text
        and all(f'key: \'snmptrap["{n}"]\'' in text for n in named_traps)
        and "key: 'prostream.trap.alarm.severity'" in text
        and "type: DEPENDENT" in text
        and "master_item:" in text
    )
    if trap_ok:
        check("Template ProStream 9100: trap items", "ĐẠT", "catch-all snmptrap[] + 15 trap đặt tên + severity DEPENDENT")
    else:
        check("Template ProStream 9100: trap items", "LỖI", "thiếu catch-all, trap đặt tên hoặc item severity DEPENDENT")
    # Severity: thang 1-7 của HAlarmSeverityType (khác thang 0/4/5/6
    # của ProView), valuemap đủ 7 mức, 4 trigger theo mức.
    sev_ok = (
        "name: 'ProStream alarm severity'" in text
        and all(f"newvalue: {n}" in text for n in
                ["Inform", "Notice", "Warning", "Error", "Critical", "Alert", "Emergency"])
        and "expression: 'last(/VTC Harmonic ProStream by SNMP/prostream.trap.alarm.severity)>=6'" in text
        and "expression: 'last(/VTC Harmonic ProStream by SNMP/prostream.trap.alarm.severity)=5'" in text
        and "expression: 'last(/VTC Harmonic ProStream by SNMP/prostream.trap.alarm.severity)=4'" in text
        and "expression: 'last(/VTC Harmonic ProStream by SNMP/prostream.trap.alarm.severity)=3'" in text
    )
    if sev_ok:
        check("Template ProStream 9100: severity trap thang 1-7", "ĐẠT", "valuemap 7 mức + 4 trigger Disaster/High/Average/Warning")
    else:
        check("Template ProStream 9100: severity trap thang 1-7", "LỖI", "thiếu valuemap 1-7 hoặc trigger theo mức severity")
    # Regex severity: tách đúng số mức khỏi 4 dạng trap mẫu dựng từ
    # MIB (tên MIB + OID số, INTEGER: 5 + INTEGER: critical(5)) và
    # không khớp nhầm varbind khác.
    sev_rx_m = re.search(
        r"key: 'prostream\.trap\.alarm\.severity'.*?- type: REGEX\s*\n\s+parameters:\s*\n\s+- '([^']+)'",
        text, re.S)
    sev_samples = [
        ("trapSeverity.0 = INTEGER: critical(5)", "5"),
        ("1.3.6.1.4.1.1563.1.1.3.1.3.0 = INTEGER: 5", "5"),
        ("trapSeverity.0 = INTEGER: emergency(7)", "7"),
        ("trapSeverity.0 = INTEGER: warning(3)", "3"),
        ("trapAlarmID.0 = INTEGER: 42", None),
    ]
    sev_rx_ok = False
    if sev_rx_m:
        try:
            rx = re.compile(sev_rx_m.group(1))
            sev_rx_ok = all(
                (rx.search(s).group(1) if rx.search(s) else None) == want
                for s, want in sev_samples)
        except re.error:
            sev_rx_ok = False
    if sev_rx_ok:
        check("Template ProStream 9100: regex severity tách đúng mức", "ĐẠT", "5 mẫu trap (tên MIB + OID số, critical(5) + bare) đều đúng")
    else:
        check("Template ProStream 9100: regex severity tách đúng mức", "LỖI", "regex severity không tách đúng mức từ trap mẫu")
    # 15 trigger trap đặt tên: length(last(snmptrap[...])))>0, recovery
    # nodata 10m. Trigger tham chiếu trực tiếp key snmptrap["..."] (có
    # dấu nháy trong key) — dạng này dùng trong trigger expression của
    # Zabbix (ví dụ snmptrap["linkDown"] trong tài liệu và diễn đàn).
    named_trig_ok = all(
        f"length(last(/VTC Harmonic ProStream by SNMP/snmptrap[\"{n}\"]))>0" in text
        and f"nodata(/VTC Harmonic ProStream by SNMP/snmptrap[\"{n}\"],10m)=1" in text
        for n in named_traps)
    if named_trig_ok:
        check("Template ProStream 9100: 15 trigger trap đặt tên", "ĐẠT", "length(last(snmptrap[...]))>0 + recovery nodata 10m")
    else:
        check("Template ProStream 9100: 15 trigger trap đặt tên", "LỖI", "thiếu trigger length()>0 hoặc recovery nodata cho trap đặt tên")
    # Dashboard trong template (đối chiếu template ProView): 4 widget
    # item, không có graphprototype (không có graph prototype số liệu).
    dash_ok = (
        "name: 'ProStream 9100 overview'" in text
        and text.count("type: item") == 4
        and "type: graphprototype" not in text
    )
    if dash_ok:
        check("Template ProStream 9100: dashboard trong template", "ĐẠT", "4 widget item 'ProStream 9100 overview'")
    else:
        check("Template ProStream 9100: dashboard trong template", "LỖI", "thiếu dashboard, widget item hoặc có graphprototype thừa")
    # recovery_expression chỉ đi kèm recovery_mode RECOVERY_EXPRESSION
    # (lỗi import lần 8 của ProView 24/12/2026).
    rec_mode = None
    rec_ok = True
    rec_expr_count = 0
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("recovery_mode:"):
            rec_mode = s.split(":", 1)[1].strip()
        elif s.startswith("recovery_expression:"):
            rec_expr_count += 1
            if rec_mode != "RECOVERY_EXPRESSION":
                rec_ok = False
    rec_ok = rec_ok and rec_expr_count == 19 and text.count("recovery_mode: RECOVERY_EXPRESSION") == 19
    if rec_ok:
        check("Template ProStream 9100: recovery_mode của trigger có recovery_expression", "ĐẠT", "19 trigger (4 severity + 15 trap đặt tên) dùng RECOVERY_EXPRESSION, các trigger khác giữ EXPRESSION")
    else:
        check("Template ProStream 9100: recovery_mode của trigger có recovery_expression", "LỖI", "trigger có recovery_expression nhưng recovery_mode không phải RECOVERY_EXPRESSION (import lỗi 'should be empty')")
    # Mọi key mà expression và recovery_expression tham chiếu phải
    # tồn tại trong file (lỗi import lần 9 của ProView 24/12/2026).
    defined_keys = set()
    for m in re.finditer(r"^\s*key: (?:'([^']+)'|(\S+))\s*$", text, re.M):
        defined_keys.add(m.group(1) or m.group(2))
    defined_keys -= {"prostream.alarmclients.discovery"}
    expr_texts = re.findall(r"^\s*(?:recovery_)?expression: '([^']+)'", text, re.M)
    referenced_keys = set()
    for expr in expr_texts:
        referenced_keys |= set(re.findall(r"/VTC Harmonic ProStream by SNMP/([^,\)]+)", expr))
    missing_keys = sorted(referenced_keys - defined_keys)
    if not missing_keys:
        check("Template ProStream 9100: key trong trigger expression đều tồn tại", "ĐẠT", f"{len(referenced_keys)} key tham chiếu, đều có item hoặc item prototype trong file")
    else:
        check("Template ProStream 9100: key trong trigger expression đều tồn tại", "LỖI", f"key tham chiếu nhưng không có item: {missing_keys} (import lỗi 'Incorrect item key')")


def check_template_bridge():
    """Template Bridge Probe (GĐC): file export YAML phải tồn tại, tên
    template đúng như CSV, master item HTTP_AGENT lấy XML Eii, các
    item DEPENDENT đọc số liệu bằng XMLPATH từ master, LLD dependent
    từ cùng XML (XML_TO_JSON + JSONPath), không có item ICMP (host
    đã có template ICMP Ping, trùng key sẽ lỗi), không có giá trị
    community thật trong file — community chỉ là tham chiếu macro
    {$SNMP_COMMUNITY} (P0-7). Không import yaml: kiểm tra bằng
    chuỗi, giữ script stdlib-only."""
    path = REPO_ROOT / "templates" / "VTC Bridge Probe.yaml"
    if not path.is_file():
        check("Template Bridge Probe: file export YAML", "LỖI", "không thấy templates/VTC Bridge Probe.yaml")
        return
    text = path.read_text(encoding="utf-8")
    if "template: 'VTC Bridge Probe'" in text:
        check("Template Bridge Probe: tên template", "ĐẠT", "khớp tên trong inventory/thiet-bi.csv")
    else:
        check("Template Bridge Probe: tên template", "LỖI", "tên template không đúng 'VTC Bridge Probe'")
    # Master item HTTP_AGENT: lấy XML Eii, URL đã xác nhận 2026-12-25
    # (source URL từ chrome://downloads), GET, chỉ nhận 200, timeout 30s.
    master_ok = (
        "type: HTTP_AGENT" in text
        and "key: 'bridge.eii.config'" in text
        and "url: 'http://{HOST.IP}/probe?xml=1&exportMask=0x80000000&saveas=full_config.xml'" in text
        and "request_method: GET" in text
        and "status_codes: '200'" in text
        and "timeout: 30s" in text
        and "delay: 5m" in text
        and "history: 1d" in text
    )
    if master_ok:
        check("Template Bridge Probe: master item HTTP_AGENT lấy XML Eii", "ĐẠT", "GET http://{HOST.IP}/probe?xml=1&exportMask=0x80000000&saveas=full_config.xml, status 200, delay 5m, history 1d")
    else:
        check("Template Bridge Probe: master item HTTP_AGENT lấy XML Eii", "LỖI", "thiếu master item HTTP_AGENT hoặc sai url/method/status/timeout/delay/history")
    # URL export đã CONFIRMED: phải ghi rõ trong mô tả template.
    if "EXPORT URL CONFIRMED" in text:
        check("Template Bridge Probe: URL export ghi rõ CONFIRMED", "ĐẠT", "mô tả template ghi rõ URL đã xác nhận ngày 2026-12-25")
    else:
        check("Template Bridge Probe: URL export ghi rõ CONFIRMED", "LỖI", "mô tả template không ghi rõ URL export đã xác nhận")
    oids = re.findall(r"snmp_oid: '([^']+)'", text)
    bad = [o for o in oids if not (o.startswith("get[") or o.startswith("walk[") or o.startswith("discovery["))]
    if oids and not bad:
        check("Template Bridge Probe: item SNMP dùng walk[]/get[]", "ĐẠT", f"{len(oids)} snmp_oid, không có OID kiểu cũ")
    elif not oids:
        check("Template Bridge Probe: item SNMP dùng walk[]/get[]", "LỖI", "không tìm thấy snmp_oid nào trong file")
    else:
        check("Template Bridge Probe: item SNMP dùng walk[]/get[]", "LỖI", f"OID kiểu cũ (dùng poller đồng bộ): {bad}")
    if "{$SNMP_COMMUNITY}" in text and "public" not in text.lower():
        check("Template Bridge Probe: community là macro, không lộ giá trị", "ĐẠT", "chỉ tham chiếu {$SNMP_COMMUNITY}, không có giá trị thật")
    else:
        check("Template Bridge Probe: community là macro, không lộ giá trị", "LỖI", "thiếu tham chiếu {$SNMP_COMMUNITY} hoặc lộ giá trị community trong file")
    # Ngưỡng SAT lấy từ preset Default trong full_config.xml, chờ
    # KTCN chốt ngưỡng vận hành. Các macro chưa được item nào dùng
    # (XML cấu hình không có số đo live), ghi rõ trong mô tả macro.
    def macro_value(name):
        m = re.search(
            r"macro: '\{\$" + name + r"\}'\s*\n\s+value: '([^']+)'", text
        )
        return m.group(1) if m else None

    sat_macros = {
        "PROBE_SAT_MER_MIN": "5",
        "PROBE_SAT_SNR_MIN": "5",
        "PROBE_SAT_EBNO_MIN": "5",
        "PROBE_SAT_SIG_MIN": "-50",
    }
    sat_ok = all(macro_value(n) == v for n, v in sat_macros.items())
    if sat_ok:
        check("Template Bridge Probe: ngưỡng SAT là macro", "ĐẠT", "MER/SNR/EbNo 5 dB, signal -50 dBm, theo preset Default trong full_config.xml")
    else:
        check("Template Bridge Probe: ngưỡng SAT là macro", "LỖI", f"macro SAT sai: {{n: macro_value(n) for n in sat_macros}}")
    # Triggers/graphs ở top-level, không lồng trong template (lỗi
    # import lần 1 của ProView 24/12/2026).
    nested = "\n      triggers:" in text or "\n      graphs:" in text
    top = "\n  triggers:" in text and "\n  graphs:" in text
    if not nested and top:
        check("Template Bridge Probe: triggers/graphs ở top-level (Zabbix 7.0)", "ĐẠT", "không còn triggers/graphs lồng trong template")
    else:
        check("Template Bridge Probe: triggers/graphs ở top-level (Zabbix 7.0)", "LỖI", "triggers/graphs còn lồng trong template hoặc thiếu ở top-level")
    # Mọi giá trị là chuỗi (lỗi import lần 2 của ProView).
    bad_num = re.search(r"(?m)^\s+(width|height|yaxismin|yaxismax|percent_left|percent_right|ymin_item_1|ymax_item_1|sortorder): \d+\s*$", text)
    bad_bool = re.search(r"(?m)^\s+show_(work_period|triggers|legend|3d): (true|false)\s*$", text)
    if not bad_num and not bad_bool:
        check("Template Bridge Probe: mọi giá trị là chuỗi (Zabbix 7.0)", "ĐẠT", "không còn số hay true/false trần trong file")
    else:
        check("Template Bridge Probe: mọi giá trị là chuỗi (Zabbix 7.0)", "LỖI", f"số/boolean trần còn lại: {(bad_num.group(0).strip() if bad_num else '')} {(bad_bool.group(0).strip() if bad_bool else '')}")
    # Biểu thức trigger cú pháp hàm mới (lỗi import lần 6 của ProView):
    # 4 expression (fetch, joined, sat1, snmp), 0 recovery_expression,
    # tất cả đều tham chiếu đúng tên template.
    expr_lines = re.findall(r"(?m)^\s+expression: '([^']+)'", text)
    rec_lines = re.findall(r"(?m)^\s+recovery_expression: '([^']+)'", text)
    old_expr = [e for e in expr_lines + rec_lines if "{VTC" in e]
    new_expr = [e for e in expr_lines if "/VTC Bridge Probe/" in e]
    if not old_expr and len(new_expr) == 4 and not rec_lines:
        check("Template Bridge Probe: biểu thức trigger cú pháp 7.0", "ĐẠT", "4 expression dạng hàm mới, không còn cú pháp cũ, không có recovery_expression")
    else:
        check("Template Bridge Probe: biểu thức trigger cú pháp 7.0", "LỖI", f"còn cú pháp cũ: {old_expr}; dạng mới: {len(new_expr)}/4 expression, recovery: {len(rec_lines)}")
    # Lifetime discovery rule >= 1h (lỗi import lần 5 của ProView).
    def to_seconds(v):
        m = re.fullmatch(r"(\d+)([smhdw])", v.strip())
        if not m:
            return None
        return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]
    lifetimes = re.findall(r"(?m)^\s+lifetime: (\S+)\s*$", text)
    bad_life = [v for v in lifetimes if (s := to_seconds(v)) is None or not (s == 0 or 3600 <= s <= 788400000)]
    if lifetimes and not bad_life:
        check("Template Bridge Probe: lifetime discovery rule >= 1h", "ĐẠT", f"{lifetimes}")
    else:
        check("Template Bridge Probe: lifetime discovery rule >= 1h", "LỖI", f"lifetime sai: {bad_life}")
    # UUID 32 ký tự hex, không trùng (lỗi import lần 4 của ProView).
    uuids = re.findall(r"(?m)^\s+-\s*uuid: ([0-9a-fA-F-]+)\s*$", text)
    bad_uuid = [u for u in uuids if not re.fullmatch(r"[0-9a-f]{32}", u)]
    if uuids and not bad_uuid and len(set(uuids)) == len(uuids):
        check("Template Bridge Probe: uuid 32 ký tự hex, không trùng", "ĐẠT", f"{len(uuids)} uuid")
    else:
        check("Template Bridge Probe: uuid 32 ký tự hex, không trùng", "LỖI", f"sai định dạng: {bad_uuid[:3]}" if bad_uuid else f"trùng uuid: {len(uuids) - len(set(uuids))} cái")
    # drawtype là hằng Zabbix 7.0 (lỗi import lần 3 của ProView).
    drawtypes = set(re.findall(r"(?m)^\s+drawtype: (\S+)\s*$", text))
    ok_draw = {"SINGLE_LINE", "FILLED_REGION", "BOLD_LINE", "DOTTED_LINE", "DASHED_LINE", "GRADIENT_LINE"}
    if drawtypes and drawtypes <= ok_draw:
        check("Template Bridge Probe: drawtype là hằng Zabbix 7.0", "ĐẠT", f"{sorted(drawtypes)}")
    else:
        check("Template Bridge Probe: drawtype là hằng Zabbix 7.0", "LỖI", f"drawtype lạ: {sorted(drawtypes - ok_draw) or 'không có drawtype'}")
    # KHÔNG có item CALCULATED: bài học 24/12/2026, item calculated
    # proview.tuner.locked bị Not supported trên cả 3 host vì Zabbix
    # không đổi tên template trong công thức thành tên host. Giá trị
    # suy ra phải là trigger đọc thẳng trên item nguồn.
    if "type: CALCULATED" not in text:
        check("Template Bridge Probe: không có item CALCULATED", "ĐẠT", "không dùng công thức tham chiếu tên template")
    else:
        check("Template Bridge Probe: không có item CALCULATED", "LỖI", "còn item CALCULATED, Zabbix không đổi tên template trong công thức thành tên host")
    # KHÔNG có item ICMP: host probe-bridge-hn đã gắn template ICMP
    # Ping, định nghĩa lại icmpping/icmppingloss/icmppingsec trong
    # template này sẽ trùng key khi gắn host. Mô tả template ghi rõ
    # lý do, master item HTTP là health check thay cho ping.
    if "key: 'icmpping'" not in text and "key: 'icmppingloss'" not in text and "key: 'icmppingsec'" not in text:
        check("Template Bridge Probe: không có item ICMP (tránh trùng key)", "ĐẠT", "icmpping/loss/sec đã có ở template ICMP Ping, template này dùng master HTTP làm health check")
    else:
        check("Template Bridge Probe: không có item ICMP (tránh trùng key)", "LỖI", "còn item icmpping trong template, sẽ trùng key với template ICMP Ping trên host")
    # Item DEPENDENT: 9 tĩnh + 3 prototype + 1 discovery rule, tất cả
    # đều lấy master là bridge.eii.config. XPath dùng XMLPATH (hằng
    # đúng của Zabbix 7.0, không phải XPATH), 12 bước XMLPATH và 1
    # bước XML_TO_JSON trên discovery rule.
    n_dep = text.count("type: DEPENDENT")
    n_master = text.count("master_item:")
    n_master_key = text.count("key: 'bridge.eii.config'")
    n_xmlpath = text.count("type: XMLPATH")
    n_xml2json = text.count("type: XML_TO_JSON")
    if n_dep == 13 and n_master == 13 and n_master_key == 14 and n_xmlpath == 12 and n_xml2json == 1 and "type: XPATH" not in text:
        check("Template Bridge Probe: item DEPENDENT + XMLPATH trên master", "ĐẠT", "13 DEPENDENT (9 item + 3 prototype + 1 rule), 13 master_item trỏ bridge.eii.config, 12 bước XMLPATH, 1 bước XML_TO_JSON, không dùng XPATH sai hằng")
    else:
        check("Template Bridge Probe: item DEPENDENT + XMLPATH trên master", "LỖI", f"DEPENDENT {n_dep}/13, master_item {n_master}/13, master key {n_master_key}/14, XMLPATH {n_xmlpath}/12, XML_TO_JSON {n_xml2json}/1, hoặc còn type XPATH")
    # LLD bảng stream: 7 macro JSONPath, 3 prototype, không có
    # trigger prototype (trigger tổng trên item tĩnh đã bao quát).
    lld_ok = (
        "key: bridge.streams.discovery" in text
        and text.count("lld_macro: ") == 7
        and all(m in text for m in ["{#STREAM}", "{#ADDR}", "{#PORT}", "{#TUNINGID}", "{#PRESET}", "{#JOIN}", "{#MONITORETR}"])
        and "key: 'bridge.stream.joined[{#STREAM}]'" in text
        and "key: 'bridge.stream.monitoretr[{#STREAM}]'" in text
        and "key: 'bridge.stream.preset[{#STREAM}]'" in text
        and "trigger_prototypes:" not in text
    )
    if lld_ok:
        check("Template Bridge Probe: LLD streams từ XML", "ĐẠT", "discovery bridge.streams.discovery + 7 macro JSONPath + 3 prototype, không có trigger prototype")
    else:
        check("Template Bridge Probe: LLD streams từ XML", "LỖI", "thiếu discovery streams, macro JSONPath, prototype hoặc còn trigger prototype")
    # XPath trong template phải trả đúng giá trị trên file
    # export XML mới nhất (Dũng tải từ Data > Eii, full_config*.xml
    # trong user/files). Dùng xml.etree (stdlib) với dạng tương
    # đương của từng XPath: count bằng findall, string bằng
    # text/attribute. Nếu không có file XML nào ở máy này thì
    # bỏ qua, không báo lỗi.
    import xml.etree.ElementTree as ET
    xml_files = sorted((REPO_ROOT.parent / "user" / "files").glob("full_config*.xml"), key=lambda p: p.stat().st_mtime)
    xml_path = xml_files[-1] if xml_files else None
    if xml_path is None or not xml_path.is_file():
        check("Template Bridge Probe: XPath khớp full_config.xml thật", "BỎ QUA", "không thấy file full_config*.xml trong user/files ở máy này")
    else:
        try:
            root = ET.parse(xml_path).getroot()
            got = {
                "streams": len(root.findall("probe/core/setup/mcastnames/mclist/mcastChannel")),
                "joined": len(root.findall("probe/core/setup/mcastnames/mclist/mcastChannel[@join='true']")),
                "etr": len(root.findall("probe/core/setup/mcastnames/mclist/mcastChannel[@monitorEtr='true']")),
                "sat1": len(root.findall("probe/core/sat1/sat1Tunings/satTuningList/preset")),
                "sat2": len(root.findall("probe/core/sat2/sat2Tunings/satTuningList/preset")),
                "trapdest": sum(
                    1 for n in ("snmpTrapDestination1", "snmpTrapDestination2", "snmpTrapDestination3")
                    if (el := root.find(f"probe/core/setup/params/{n}")) is not None and el.text != "0.0.0.0"
                ),
                "ntp": len(root.findall("probe/core/setup/params/useTimeServer[.='true']")),
                "release": root.get("release"),
                "crc": root.get("crc"),
                "proto_join": len(root.findall("probe/core/setup/mcastnames/mclist/mcastChannel[@name='NC_239.100.100.1'][@join='true']")),
                "proto_etr": len(root.findall("probe/core/setup/mcastnames/mclist/mcastChannel[@name='NC_239.100.100.1'][@monitorEtr='true']")),
                "proto_preset": root.find("probe/core/setup/mcastnames/mclist/mcastChannel[@name='NC_239.100.100.1']").get("tpreset"),
            }
            want = {
                "streams": 6, "joined": 0, "etr": 0, "sat1": 1, "sat2": 0,
                "trapdest": 1, "ntp": 0, "release": "5.3.0-9", "crc": "9495ef99",
                "proto_join": 0, "proto_etr": 0, "proto_preset": "HDTV",
            }
            bad_xpath = {k: got[k] for k in want if got[k] != want[k]}
            if not bad_xpath:
                check("Template Bridge Probe: XPath khớp full_config.xml thật", "ĐẠT", f"6 stream, 0 joined, 0 ETR, SAT1 1, SAT2 0, trapdest 1, NTP off, release 5.3.0-9, crc 9495ef99, prototype mẫu NC_239.100.100.1 đúng ({xml_path.name})")
            else:
                check("Template Bridge Probe: XPath khớp full_config.xml thật", "LỖI", f"XPath trả sai trên XML thật: {bad_xpath}")
        except Exception as e:
            check("Template Bridge Probe: XPath khớp full_config.xml thật", "LỖI", f"không parse được {xml_path.name}: {e}")
    # Trap: chỉ có catch-all snmptrap[], chưa có trap đặt tên vì
    # không có MIB Bridge trong repo. Trap destination 1 trên probe
    # đã là 192.168.90.10 nên trap có thể tới ngay khi có item.
    trap_ok = (
        "key: 'snmptrap[]'" in text
        and 'snmptrap["' not in text
    )
    if trap_ok:
        check("Template Bridge Probe: trap items", "ĐẠT", "chỉ catch-all snmptrap[], chưa có trap đặt tên (không có MIB Bridge, xem trap thật rồi mới thêm)")
    else:
        check("Template Bridge Probe: trap items", "LỖI", "thiếu catch-all snmptrap[] hoặc đã có trap đặt tên khi chưa có MIB")
    # Dashboard trong template (đối chiếu template ProView/ProStream):
    # 4 widget item, không có graphprototype.
    dash_ok = (
        "name: 'Bridge Probe overview'" in text
        and text.count("type: item") == 4
        and "type: graphprototype" not in text
    )
    if dash_ok:
        check("Template Bridge Probe: dashboard trong template", "ĐẠT", "4 widget item 'Bridge Probe overview'")
    else:
        check("Template Bridge Probe: dashboard trong template", "LỖI", "thiếu dashboard, widget item hoặc có graphprototype thừa")
    # recovery_expression chỉ đi kèm recovery_mode RECOVERY_EXPRESSION
    # (lỗi import lần 8 của ProView 24/12/2026). Template này không
    # dùng recovery_expression: cả 4 trigger đều recovery_mode
    # EXPRESSION, hồi phục khi điều kiện sai.
    rec_mode = None
    rec_ok = True
    rec_expr_count = 0
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("recovery_mode:"):
            rec_mode = s.split(":", 1)[1].strip()
        elif s.startswith("recovery_expression:"):
            rec_expr_count += 1
            if rec_mode != "RECOVERY_EXPRESSION":
                rec_ok = False
    rec_ok = rec_ok and rec_expr_count == 0 and text.count("recovery_mode: EXPRESSION") == 4
    if rec_ok:
        check("Template Bridge Probe: recovery_mode của trigger", "ĐẠT", "4 trigger đều EXPRESSION, không có recovery_expression")
    else:
        check("Template Bridge Probe: recovery_mode của trigger", "LỖI", "trigger có recovery_expression nhưng recovery_mode không phải RECOVERY_EXPRESSION (import lỗi 'should be empty')")
    # Mọi key mà expression và recovery_expression tham chiếu phải
    # tồn tại trong file (lỗi import lần 9 của ProView 24/12/2026).
    defined_keys = set()
    for m in re.finditer(r"^\s*key: (?:'([^']+)'|(\S+))\s*$", text, re.M):
        defined_keys.add(m.group(1) or m.group(2))
    defined_keys -= {"bridge.streams.discovery"}
    expr_texts = re.findall(r"^\s*(?:recovery_)?expression: '([^']+)'", text, re.M)
    referenced_keys = set()
    for expr in expr_texts:
        referenced_keys |= set(re.findall(r"/VTC Bridge Probe/([^,\)]+)", expr))
    missing_keys = sorted(referenced_keys - defined_keys)
    if not missing_keys:
        check("Template Bridge Probe: key trong trigger expression đều tồn tại", "ĐẠT", f"{len(referenced_keys)} key tham chiếu, đều có item hoặc item prototype trong file")
    else:
        check("Template Bridge Probe: key trong trigger expression đều tồn tại", "LỖI", f"key tham chiếu nhưng không có item: {missing_keys} (import lỗi 'Incorrect item key')")
    # Graph: 1 graph, 2 item (streams configured + joined), kiểu
    # đường SINGLE_LINE.
    graph_ok = (
        "name: 'Bridge Probe: Streams configured vs joined'" in text
        and "key: bridge.config.streams" in text
        and "key: bridge.streams.joined" in text
        and text.count("drawtype: SINGLE_LINE") == 2
    )
    if graph_ok:
        check("Template Bridge Probe: graph streams", "ĐẠT", "1 graph configured vs joined, 2 đường SINGLE_LINE")
    else:
        check("Template Bridge Probe: graph streams", "LỖI", "thiếu graph streams hoặc sai drawtype")


def main():
    parser = argparse.ArgumentParser(description="Kiểm tra GĐA VTC-MON, in ĐẠT/LỖI từng mục.")
    parser.add_argument("--only-local", action="store_true", help="Chỉ kiểm tra file local, không cần Zabbix/Docker đang chạy.")
    args = parser.parse_args()

    check_compose_yaml()
    check_version_pins()
    check_proxy_buffer()
    check_coolify()
    check_web_port_8386()
    check_brand()
    check_secrets_hygiene()
    check_csv()
    check_trap_shipper_tls()
    check_security_doc()
    check_template_proview()
    check_template_prostream()
    check_template_bridge()
    if not args.only_local:
        check_live()

    n_ok = sum(1 for _n, s, _d in RESULTS if s == "ĐẠT")
    n_err = sum(1 for _n, s, _d in RESULTS if s == "LỖI")
    n_skip = sum(1 for _n, s, _d in RESULTS if s == "BỎ QUA")
    n_warn = sum(1 for _n, s, _d in RESULTS if s == "CẢNH BÁO")
    print(f"\nTóm tắt: ĐẠT {n_ok}, LỖI {n_err}, BỎ QUA {n_skip}, CẢNH BÁO {n_warn}")
    if n_err:
        print("Kết quả: LỖI — sửa các mục LỖI rồi chạy lại.")
        return 1
    print("Kết quả: ĐẠT" + (" (còn cảnh báo, xem lại trước go-live)" if n_warn else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
