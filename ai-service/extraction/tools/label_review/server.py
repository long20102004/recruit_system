"""Giao diện rà nhãn test50, chạy cục bộ (chỉ dùng thư viện chuẩn).

    cd ai-service/extraction && python3 tools/label_review/server.py

CV có thông tin cá nhân thật: máy chủ chỉ nghe trên 127.0.0.1 và chỉ phục vụ 50 CV của test50.
Nhãn gốc (gold.jsonl) không bị sửa; bản rà nằm ở data/retrain_v8/test50/human_review/ (gitignore).
Giao diện cố ý không hiện dự đoán của mô hình, để người rà không bị kéo theo kết quả.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import threading
import webbrowser

ROOT = Path(__file__).resolve().parents[2]
TEST = ROOT / "data/retrain_v8/test50"
PDF_DIR = ROOT.parents[1] / "dataset/all_pdf"
PAGE = Path(__file__).with_name("index.html")
SECTIONS = ("personal_info", "objective", "education", "experience", "personal_projects",
            "skills", "certificates", "honours", "languages")
# str = chuỗi hoặc null, int = số nguyên hoặc null, list = danh sách chuỗi
ITEM = {
    "personal_info": {"full_name": str, "email": str, "phone": str, "github_url": str},
    "education": {"school": str, "major": str, "start_year": int, "end_year": int, "gpa": str},
    "experience": {"company": str, "job_title": str, "start_date": str, "end_date": str, "description": list},
    "personal_projects": {"name": str, "role": str, "team_size": int, "start_date": str, "end_date": str,
                          "github_url": str, "description": list, "tech_stack": list},
    "languages": {"language": str, "note": str},
}
PRIORITY = {"pdf-039", "pdf-042", "pdf-126", "pdf-144", "pdf-046", "pdf-175"}  # review/README.md
LOCK = threading.Lock()


def _leaf(value, kind, where: str, errors: list[str]) -> None:
    if kind is list:
        if not isinstance(value, list) or any(not isinstance(v, str) or not v.strip() for v in value):
            errors.append(f"{where}: cần danh sách chuỗi, không có mục trống")
    elif value is None:
        return
    elif kind is int:
        if not isinstance(value, int) or isinstance(value, bool):
            errors.append(f"{where}: cần số nguyên")
    elif not isinstance(value, str) or not value.strip():
        errors.append(f"{where}: cần chuỗi hoặc để trống (null)")


def validate(label: dict) -> list[str]:
    """Trả về danh sách lỗi lược đồ; rỗng nếu nhãn hợp lệ."""
    if not isinstance(label, dict) or tuple(label) != SECTIONS:
        return ["Nhãn phải có đủ 9 mục đúng thứ tự"]
    errors: list[str] = []
    for section in SECTIONS:
        value, fields = label[section], ITEM.get(section)
        if section == "objective":
            _leaf(value, str, section, errors)
        elif fields is None:
            _leaf(value, list, section, errors)
        else:
            items = [value] if section == "personal_info" else value
            if not isinstance(items, list):
                errors.append(f"{section}: cần danh sách")
                continue
            for i, item in enumerate(items):
                where = section if section == "personal_info" else f"{section}[{i + 1}]"
                if not isinstance(item, dict) or tuple(item) != tuple(fields):
                    errors.append(f"{where}: sai bộ trường")
                    continue
                for name, kind in fields.items():
                    _leaf(item[name], kind, f"{where}.{name}", errors)
                if section != "personal_info" and not any(item.values()):
                    errors.append(f"{where}: mục trống, hãy xóa")
    return errors


class Store:
    def __init__(self, test: Path = TEST) -> None:  # test: thư mục có gold.jsonl
        self.dir = test / "human_review"
        self.rows = {}
        for line in (test / "gold.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                self.rows[row["id"]] = row
        fixes = test / "label_fixes.json"
        self.fixes: dict[str, list] = {}
        for fix in json.loads(fixes.read_text(encoding="utf-8")) if fixes.exists() else []:
            self.fixes.setdefault(fix["doc"], []).append({"field": fix["field"], "reason": fix["reason"]})

    def original(self, doc: str) -> dict:
        return json.loads(self.rows[doc]["output"])

    def review(self, doc: str) -> dict | None:
        path = self.dir / f"{doc}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def summary(self) -> list[dict]:
        out = []
        for doc in sorted(self.rows):
            r = self.review(doc) or {}
            changed = [s for s in SECTIONS if r and r["label"][s] != self.original(doc)[s]]
            out.append({"id": doc, "done": bool(r.get("done")), "checked": sum(r.get("checked", {}).values()),
                        "flag": bool(r.get("flag")), "changed": changed, "priority": doc in PRIORITY})
        return out

    def document(self, doc: str) -> dict:
        r = self.review(doc) or {}
        return {"id": doc, "text": self.rows[doc]["input"], "original": self.original(doc),
                "label": r.get("label") or self.original(doc), "checked": r.get("checked", {}),
                "note": r.get("note", ""), "flag": bool(r.get("flag")), "done": bool(r.get("done")),
                "fixes": self.fixes.get(doc, [])}

    def save(self, doc: str, body: dict) -> dict:
        checked = {s: bool(body.get("checked", {}).get(s)) for s in SECTIONS}
        errors = validate(body.get("label"))
        done = bool(body.get("done"))
        if done and (errors or not all(checked.values())):
            raise ValueError("; ".join(errors) or "Chưa xác nhận đủ 9 mục")
        if errors and tuple(body.get("label") or ()) != SECTIONS:
            raise ValueError(errors[0])
        now = datetime.now().isoformat(timespec="seconds")
        record = {"id": doc, "label": body["label"], "checked": checked, "note": str(body.get("note", "")),
                  "flag": bool(body.get("flag")), "done": done, "reviewer": str(body.get("reviewer", "")).strip(),
                  "saved_at": now}
        with LOCK:
            self.dir.mkdir(exist_ok=True)
            path = self.dir / f"{doc}.json"
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, path)
        return {"saved_at": now, "errors": errors}

    def export(self) -> dict:
        """Ghi gold_human.jsonl khi đủ CV đã rà; từ chối nếu còn thiếu."""
        records = {doc: self.review(doc) for doc in sorted(self.rows)}
        missing = [doc for doc, r in records.items() if not r or not r["done"]]
        if missing:
            raise ValueError(f"Còn {len(missing)} CV chưa rà xong: {', '.join(missing[:8])}{'…' if len(missing) > 8 else ''}")
        bad = [f"{doc}: {validate(r['label'])[0]}" for doc, r in records.items() if validate(r["label"])]
        if bad:
            raise ValueError("; ".join(bad[:3]))
        path = self.dir / "gold_human.jsonl"
        lines = [json.dumps({**self.rows[doc], "output": json.dumps(r["label"], ensure_ascii=False)}, ensure_ascii=False)
                 for doc, r in records.items()]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        changed = {s: sum(r["label"][s] != self.original(doc)[s] for doc, r in records.items()) for s in SECTIONS}
        return {"path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                "changed_cvs": sum(r["label"] != self.original(doc) for doc, r in records.items()), "changed": changed}


def handler(store: Store, port: int):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # không ghi đường dẫn CV ra terminal
            pass

        def reply(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def json(self, code: int, data) -> None:
            self.reply(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def doc(self, prefix: str) -> str | None:
            doc = self.path[len(prefix):].split("?")[0].split("#")[0]
            return doc if doc in store.rows else None

        def allowed(self) -> bool:  # chặn trang web khác gọi vào máy chủ cục bộ
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

        def do_GET(self) -> None:
            if not self.allowed():
                return self.json(403, {"error": "Chỉ truy cập từ máy này"})
            if self.path == "/":
                return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/list":
                return self.json(200, store.summary())
            if self.path.startswith("/api/doc/") and (doc := self.doc("/api/doc/")):
                return self.json(200, store.document(doc))
            if self.path.startswith("/pdf/") and (doc := self.doc("/pdf/")):
                path = PDF_DIR / f"{re.sub('^(pdf|v9)-', '', doc)}.pdf"
                if path.exists():
                    return self.reply(200, path.read_bytes(), "application/pdf")
            self.json(404, {"error": "Không tìm thấy"})

        def do_POST(self) -> None:
            if not self.allowed() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self.json(403, {"error": "Yêu cầu không hợp lệ"})
            try:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(size, 2_000_000)) or b"{}")
                if self.path == "/api/export":
                    return self.json(200, store.export())
                if self.path.startswith("/api/doc/") and (doc := self.doc("/api/doc/")):
                    return self.json(200, store.save(doc, body))
            except (ValueError, KeyError, AttributeError) as ex:
                return self.json(400, {"error": str(ex)})
            self.json(404, {"error": "Không tìm thấy"})

    return Handler


def main() -> None:
    global PDF_DIR
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--set", type=Path, default=TEST, help="thư mục chứa gold.jsonl (mặc định test50 của v8)")
    ap.add_argument("--pdf-dir", type=Path, default=PDF_DIR, help="thư mục PDF; id v9-NNN -> NNN.pdf")
    args = ap.parse_args()
    PDF_DIR = args.pdf_dir.resolve()
    store = Store(args.set.resolve())
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(store, args.port))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Rà nhãn {len(store.rows)} CV: {url}\nBản rà lưu ở {store.dir}\nCtrl+C để dừng.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng.")


if __name__ == "__main__":
    main()
