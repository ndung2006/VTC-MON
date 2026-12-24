#!/usr/bin/env python3
"""Import Zabbix template từ templates/ qua configuration.import.

VTC-MON — GĐB. Import mọi file *.yaml trong templates/ (trừ README)
lên Zabbix qua API JSON-RPC configuration.import.

Token API:
- Lấy từ biến môi trường ZBX_API_TOKEN, KHÔNG hardcode, KHÔNG ghi
  token vào file hay log.
- Token tạo trong Zabbix UI: Administration -> General -> API tokens.
- Quyền tối thiểu: chỉ đủ quyền import cấu hình (template, item,
  discovery rule, trigger, graph, value map, template dashboard).
- Token có hạn sử dụng; hết hạn thì tạo token mới.
- 1 token cho 1 script: không dùng chung token này cho script khác.
- Token CHƯA CÓ: script báo lỗi rõ ràng và dừng, không gọi API.

Cách dùng:
    export ZBX_API_TOKEN='<token>'
    python3 scripts/import-templates.py --dry-run
    python3 scripts/import-templates.py --file templates/VTC Harmonic ProView 7100 by SNMP.yaml
    python3 scripts/import-templates.py --yes

Mặc định (không có --yes) script hỏi xác nhận trước khi gọi API.

Rules của configuration.import (đặt tường minh cho mỗi lần import):
- templates, items, discoveryRules, triggers, graphs, valueMaps,
  templateDashboards: createMissing true, updateExisting true,
  deleteMissing false (không xóa bất cứ thứ gì trên server).

Chỉ dùng stdlib (urllib, json, argparse, sys, os).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_URL = "https://mon.vtctech.xyz"

# Rules của configuration.import: tạo mới + cập nhật, không xóa.
IMPORT_RULES = {
    "templates": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "items": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "discoveryRules": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "triggers": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "graphs": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "valueMaps": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
    "templateDashboards": {"createMissing": True, "updateExisting": True, "deleteMissing": False},
}


def api_call(url, token, method, params):
    """Gọi một phương thức JSON-RPC của Zabbix, trả về kết quả.

    Lỗi HTTP hay lỗi JSON-RPC đều ném ra ngoại lệ có thông báo rõ ràng.
    Token chỉ đi trong header Authorization, không in ra log."""
    payload = json.dumps(
        {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    ).encode("utf-8")
    request = urllib.request.Request(
        url.rstrip("/") + "/api_jsonrpc.php",
        data=payload,
        headers={
            "Content-Type": "application/json-rpc",
            "Authorization": "Bearer " + token,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} từ {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"không nối được tới {url}: {exc.reason}") from exc
    if "error" in body:
        err = body["error"]
        raise RuntimeError(
            f"lỗi API {method}: {err.get('message', '')} "
            f"(code {err.get('code', '')}, data {err.get('data', '')})"
        )
    return body.get("result")


def import_file(url, token, path):
    """Import 1 file template lên Zabbix, trả về (ok, thông báo).

    configuration.import chỉ trả true khi thành công, không trả số
    lượng; vì vậy chỉ in số lượng khi API trả về các id (nếu có)."""
    text = path.read_text(encoding="utf-8")
    params = {
        "format": "yaml",
        "rules": IMPORT_RULES,
        "source": text,
    }
    result = api_call(url, token, "configuration.import", params)
    counts = []
    if isinstance(result, dict):
        for key in (
            "templateids",
            "itemids",
            "discoveryruleids",
            "triggerids",
            "graphids",
            "valuemapids",
            "templatedashboardids",
        ):
            ids = result.get(key)
            if ids:
                counts.append(f"{key}={len(ids)}")
    detail = ", ".join(counts) if counts else "API chỉ trả true, không có số lượng"
    return True, f"imported ({detail})"


def collect_files(only_file):
    """Danh sách file sẽ import: 1 file nếu có --file, nếu không thì
    mọi file *.yaml trong templates/ (trừ README)."""
    if only_file:
        path = Path(only_file)
        if not path.is_file():
            raise RuntimeError(f"không thấy file: {only_file}")
        return [path]
    files = sorted(p for p in TEMPLATES_DIR.glob("*.yaml") if p.is_file())
    if not files:
        raise RuntimeError(f"không có file *.yaml nào trong {TEMPLATES_DIR}")
    return files


def main():
    parser = argparse.ArgumentParser(
        description="Import template YAML trong templates/ lên Zabbix."
    )
    parser.add_argument(
        "--url", default=DEFAULT_URL, help=f"URL Zabbix (mặc định {DEFAULT_URL})"
    )
    parser.add_argument(
        "--file", default=None, help="chỉ import 1 file thay vì cả thư mục templates/"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="chỉ liệt kê file sẽ import, không gọi API",
    )
    parser.add_argument(
        "--yes", action="store_true", help="bỏ qua hỏi xác nhận trước khi gọi API"
    )
    args = parser.parse_args()

    try:
        files = collect_files(args.file)
    except RuntimeError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    print("File sẽ import:")
    for path in files:
        print(f"  - {path}")
    if args.dry_run:
        print(f"Dry-run: {len(files)} file, không gọi API.")
        return 0

    token = os.environ.get("ZBX_API_TOKEN")
    if not token:
        print(
            "LỖI: chưa có token API. Đặt biến môi trường ZBX_API_TOKEN "
            "rồi chạy lại.\n"
            "Tạo token trong Zabbix UI: Administration -> General -> "
            "API tokens (quyền tối thiểu, có hạn, 1 token cho 1 script).",
            file=sys.stderr,
        )
        return 1

    if not args.yes:
        try:
            answer = input(
                f"Import {len(files)} file lên {args.url}? Gõ 'yes' để tiếp tục: "
            )
        except EOFError:
            print("Đã hủy, không import file nào.")
            return 1
        if answer.strip().lower() != "yes":
            print("Đã hủy, không import file nào.")
            return 1

    failed = 0
    for path in files:
        try:
            _ok, detail = import_file(args.url, token, path)
            print(f"OK: {path.name} — {detail}")
        except (RuntimeError, ValueError, OSError) as exc:
            failed += 1
            print(f"LỖI: {path.name} — {exc}", file=sys.stderr)
    if failed:
        print(f"Kết quả: {len(files) - failed}/{len(files)} file imported, {failed} lỗi.")
        return 1
    print(f"Kết quả: {len(files)}/{len(files)} file imported.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
