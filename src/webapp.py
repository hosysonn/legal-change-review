"""Local HR policy review app: ingestion, weak labels, saved reviews and reports."""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import re
import tempfile
import threading
import uuid
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .semantic_jobs import SemanticJobs
from .database import SQLiteStore
from .catalog import snapshot as catalog_snapshot
from .workspaces import WorkspaceManager
from .ingest import SUPPORTED, read_docx, read_pdf, read_txt
from .reporting import NOTICE, compare_review_runs, report_csv, report_docx, report_html
from .diff_analyzer import analyze_passage_diff
from .review_service import ReviewEngine, annotations, atomic_text, ingest_documents, intake_state, merge_labels, reviewed, save_annotations
from .data import read_jsonl

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PRIVATE = ROOT / "private_hr_docs"
REAL = ROOT / "data" / "real_hr"
PUBLIC = ROOT / "data" / "public_hr_corpus"
# App copy uses the current catalog; the original benchmark (with qrels) stays frozen.
APP_DEMO = ROOT / "data" / "app_workspaces" / "expanded_pilot_hr"
DEMO = APP_DEMO if (APP_DEMO / "documents.jsonl").exists() else ROOT / "data" / "expanded_pilot_hr"
MAX_UPLOAD = 20 * 1024 * 1024
MAX_REQUEST = ((MAX_UPLOAD + 2) // 3) * 4 + 100000
APP_LOCK = threading.RLock()
STORE = None
ENGINE_CACHE = {}
SEMANTIC_MANAGERS = {}
RUNTIME_ROOT = Path(__file__).resolve().parents[1]
DISPLAY_NAMES = {
    "VN-HR-001": "Nghỉ lễ Quốc khánh",
    "VN-HR-002": "Đơn phương chấm dứt hợp đồng",
    "VN-HR-003": "Tự ý bỏ việc và chấm dứt hợp đồng",
    "VN-HR-005": "Thanh toán khi chấm dứt hợp đồng",
    "VN-HR-006": "Thời gian thử việc",
    "VN-HR-007": "Giới hạn làm thêm giờ",
    "VN-HR-008": "Phương án sử dụng lao động",
    "VN-HR-009": "Thôi việc do cơ cấu hoặc lý do kinh tế",
}


def get_store():
    global STORE
    if STORE is None:
        STORE = SQLiteStore(ROOT / "data" / "legal_review.sqlite3")
    return STORE



def semantic_jobs():
    store = get_store()
    key = (str(ROOT.resolve()), str(store.path.resolve()))
    if key not in SEMANTIC_MANAGERS:
        SEMANTIC_MANAGERS[key] = SemanticJobs(ROOT, RUNTIME_ROOT, store, APP_LOCK)
    return SEMANTIC_MANAGERS[key]


def workspaces():
    return WorkspaceManager(ROOT, get_store(), PUBLIC, DEMO, REAL, PRIVATE)


def active_data(workspace_id=None):
    manager = workspaces()
    return manager.folder(manager.resolve(workspace_id))


def data_mode(folder):
    return "public" if folder == PUBLIC else "demo" if folder == DEMO else "real"


def dataset_note(folder):
    if folder == PUBLIC:
        return "Kho minh họa: dự thảo nội quy PVN năm 2020, chưa xác nhận ban hành hoặc hiện hành."
    if folder == DEMO:
        return "Tài liệu HR mô phỏng để minh họa."
    workspace = workspaces().get(folder.name)
    name = workspace["name"] if workspace else "Kho nội bộ"
    return name + " · Tài liệu do người dùng tải lên; cần xác nhận phiên bản áp dụng."


def engine(folder):
    store = get_store()
    store.sync(folder)
    signature = tuple((folder / name).stat().st_mtime_ns if (folder / name).exists() else 0
                      for name in ("documents.jsonl", "changes.jsonl", "annotation_pairs.csv"))
    config_path = ROOT / "data" / "bm25_config.json"
    signature += (config_path.stat().st_mtime_ns if config_path.exists() else 0, store.version(folder.name))
    key = str(folder.resolve())
    if key not in ENGINE_CACHE or ENGINE_CACHE[key][0] != signature:
        config = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}
        instance = ReviewEngine(folder, config, store=store)
        for change in instance.changes:
            change["display_name"] = change.get("display_name") or DISPLAY_NAMES.get(change["id"], change.get("change_name", change["id"]))
        ENGINE_CACHE[key] = (signature, instance)
    return ENGINE_CACHE[key][1]


def send_bytes(handler, status, raw, content_type, filename=None):
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    if filename:
        handler.send_header("Content-Disposition", 'attachment; filename="' + filename + '"')
    handler.end_headers()
    handler.wfile.write(raw)


def send_json(handler, status, obj):
    send_bytes(handler, status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
               "application/json; charset=utf-8")


def review_template(folder, title):
    workspace = workspaces().get(folder.name)
    run = {"id": uuid.uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(),
           "dataset": folder.name, "mode": data_mode(folder), "dataset_note": dataset_note(folder),
           "title": title, "method": "BM25", "notice": NOTICE,
           "documents": len(engine(folder).docs),
           "workspace_id": folder.name,
           "workspace_name": workspace["name"] if workspace else folder.name,
           "catalog": catalog_snapshot(ROOT, folder, engine(folder).changes),
           "intake": intake_state(workspaces().upload_folder(workspace), folder)
                     if workspace and workspace["kind"] == "company" else None}
    return run


def new_review(folder, groups, title):
    run = {**review_template(folder, title), "groups": groups}
    get_store().save_review(run)
    return run


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    def do_GET(self):
        try:
            with APP_LOCK:
                return self.handle_get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except ValueError as error:
            send_json(self, 400, {"error": str(error)})
        except Exception as error:
            send_json(self, 500, {"error": "Không đọc được dữ liệu: " + str(error)})

    def handle_get(self):
        parsed = urlparse(self.path)
        path = parsed.path
        manager = workspaces()
        if path == "/api/workspaces":
            rows = manager.list()
            for workspace in rows:
                data_file = manager.folder(workspace) / "documents.jsonl"
                workspace["documents"] = sum(bool(line.strip()) for line in data_file.read_text(encoding="utf-8-sig").splitlines()) if data_file.exists() else 0
                workspace["uploaded_files"] = (sum(p.is_file() and p.suffix.lower() in SUPPORTED for p in manager.upload_folder(workspace).rglob("*"))
                                               if workspace["kind"] == "company" else 0)
            return send_json(self, 200, {"workspaces": rows, "active_id": manager.default_id()})
        workspace_id = parse_qs(parsed.query).get("workspace_id", [None])[0]
        if path.startswith("/api/"):
            workspace = manager.resolve(workspace_id, allow_archived=path.startswith("/api/reviews"))
            folder = manager.folder(workspace)
        if path == "/api/status":
            get_store().sync(folder)
            instance = engine(folder)
            labels = list(instance.labels.values())
            counts = Counter(r.get("label", "") for r in labels)
            documents = {}
            for doc in instance.docs:
                doc_id = doc["document_id"]
                if doc_id not in documents:
                    documents[doc_id] = {"id": doc_id, "title": doc.get("title", doc_id), "passages": 0,
                                         "source_url": doc.get("source_url", ""),
                                         "source_file": doc.get("source_file", ""),
                                         "status": doc.get("source_document_status", "")}
                documents[doc_id]["passages"] += 1
            return send_json(self, 200, {
                "mode": data_mode(folder), "dataset": folder.name, "documents": len(instance.docs),
                "source_documents": list(documents.values()), "changes": len(instance.changes),
                "database": "SQLite", "upload_dir": manager.upload_folder(workspace).name if workspace["kind"] == "company" else "",
                "workspace": workspace, "workspace_id": workspace["id"],
                "dataset_note": dataset_note(folder),
                "label_counts": dict(counts), "user_reviewed": sum(reviewed(r) for r in labels),
                "annotation_pairs": len(labels), "method": "BM25", "notice": NOTICE,
                "semantic": semantic_jobs().info(workspace["id"]),
                "catalog": catalog_snapshot(ROOT, folder, instance.changes),
                "intake": intake_state(manager.upload_folder(workspace), folder)
                          if workspace["kind"] == "company" else None})
        job_match = re.fullmatch(r"/api/semantic/jobs/([a-f0-9]{32})", path)
        if job_match:
            if not workspace_id:
                raise ValueError("Cần chỉ rõ kho của lượt BGE-M3.")
            result = semantic_jobs().status(job_match[1], workspace["id"])
            return send_json(self, 200 if result else 404,
                             result or {"error": "Không tìm thấy lượt BGE-M3 trong kho này."})
        if path == "/api/changes":
            return send_json(self, 200, engine(folder).changes)
        if path == "/api/catalog/check":
            instance = engine(folder)
            snap = catalog_snapshot(ROOT, folder, instance.changes)
            today_str = datetime.now(timezone.utc).date().isoformat()
            days_left = None
            if snap.get("next_refresh_before"):
                try:
                    d_target = datetime.strptime(snap["next_refresh_before"], "%Y-%m-%d").date()
                    days_left = (d_target - datetime.now(timezone.utc).date()).days
                except ValueError:
                    pass
            domain_counts = Counter(c.get("domain_label") or "Lao động & Nhân sự" for c in instance.changes)
            return send_json(self, 200, {
                "checked_at": today_str,
                "catalog": snap,
                "days_until_refresh": days_left,
                "total_topics": len(instance.changes),
                "custom_topics": sum(1 for c in instance.changes if str(c.get("id", "")).startswith("CUSTOM-")),
                "domains": dict(domain_counts),
            })
        if path == "/api/database/stats":
            store = get_store()
            store.sync(folder)
            return send_json(self, 200, store.stats(folder.name))
        if path == "/api/database/backup":
            raw_db = get_store().backup_bytes()
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            return send_bytes(self, 200, raw_db, "application/octet-stream",
                              f"legal_review_backup_{stamp}.sqlite3")
        if path == "/api/analytics":
            store = get_store()
            store.sync(folder)
            data = store.analytics(folder.name)
            bench_path = ROOT / "artifacts" / "benchmark_4methods.json"
            if bench_path.exists():
                try:
                    data["benchmark"] = json.loads(bench_path.read_text(encoding="utf-8"))
                except Exception:
                    pass
            return send_json(self, 200, data)
        if path == "/api/reviews/compare":
            qs = parse_qs(parsed.query)
            base_id = (qs.get("base_id") or [""])[0].strip()
            target_id = (qs.get("target_id") or [""])[0].strip()
            if not base_id or not target_id:
                raise ValueError("Cần chọn đủ 2 báo cáo (base_id và target_id) để so sánh.")
            store = get_store()
            base_run = store.review(base_id)
            target_run = store.review(target_id)
            if base_run is None or target_run is None:
                return send_json(self, 404, {"error": "Không tìm thấy một hoặc cả hai báo cáo cần so sánh."})
            if workspace_id and (base_run["dataset"] != workspace["id"] or target_run["dataset"] != workspace["id"]):
                return send_json(self, 404, {"error": "Báo cáo không thuộc kho công ty đang chọn."})
            return send_json(self, 200, compare_review_runs(base_run, target_run))
        if path == "/api/reviews":
            return send_json(self, 200, get_store().reviews(folder.name))
        match = re.fullmatch(r"/api/reviews/([a-f0-9]{32})(?:/(csv|html|docx))?", path)
        if match:
            run = get_store().review(match[1])
            if run is None or (workspace_id and run["dataset"] != workspace["id"]):
                return send_json(self, 404, {"error": "Không tìm thấy báo cáo."})
            only_relevant = parse_qs(parsed.query).get("only_relevant", [""])[0] in ("1", "true")
            export_run = run
            if only_relevant:
                kept_groups = []
                for g in run.get("groups", []):
                    kept = [r for r in g.get("results", []) if str(r.get("weak_label", "")) == "1"]
                    if kept:
                        kept_groups.append({**g, "results": kept})
                export_run = {
                    **run,
                    "title": "[Danh sách cần sửa] " + str(run.get("title", "")),
                    "groups": kept_groups,
                    "dataset_note": str(run.get("dataset_note", "")) + " · Bản rút gọn chỉ gồm các đoạn Liên quan.",
                }
            if match[2] == "csv":
                prefix = "viec-can-sua-" if only_relevant else "ra-soat-"
                return send_bytes(self, 200, report_csv(export_run), "text/csv; charset=utf-8",
                                  prefix + run["id"][:8] + ".csv")
            if match[2] == "html":
                prefix = "viec-can-sua-" if only_relevant else "bao-cao-"
                return send_bytes(self, 200, report_html(export_run), "text/html; charset=utf-8",
                                  prefix + run["id"][:8] + ".html")
            if match[2] == "docx":
                prefix = "de-xuat-sua-" if only_relevant else "bao-cao-"
                return send_bytes(
                    self, 200, report_docx(export_run, only_relevant=only_relevant),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    prefix + run["id"][:8] + ".docx",
                )
            return send_json(self, 200, run)
        target = WEB / "index.html" if path == "/" else (WEB / path.lstrip("/")).resolve()
        if WEB.resolve() not in target.resolve().parents or not target.is_file():
            return send_json(self, 404, {"error": "Không tìm thấy trang."})
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or target.suffix == ".js":
            content_type += "; charset=utf-8"
        return send_bytes(self, 200, target.read_bytes(), content_type)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > MAX_REQUEST:
                return send_json(self, 413, {"error": "Tệp quá lớn. Tối đa 20 MB mỗi tệp."})
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("Nội dung yêu cầu phải là một đối tượng JSON.")
            with APP_LOCK:
                return self.handle_post(urlparse(self.path).path, body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, TypeError, KeyError) as error:
            send_json(self, 400, {"error": str(error)})
        except Exception as error:
            send_json(self, 500, {"error": "Không hoàn tất xử lý: " + str(error)})

    def handle_post(self, path, body):
        manager = workspaces()
        if path == "/api/workspaces":
            workspace = manager.create(body.get("name", ""))
            return send_json(self, 201, {"workspace": workspace})
        if path == "/api/workspaces/select":
            workspace = manager.select(str(body.get("workspace_id", "")))
            return send_json(self, 200, {"workspace": workspace})
        if path == "/api/workspaces/archive":
            if not isinstance(body.get("archived"), bool):
                raise ValueError("Trạng thái lưu trữ không hợp lệ.")
            semantic_jobs().assert_idle(str(body.get("workspace_id", "")))
            workspace = manager.archive(str(body.get("workspace_id", "")), body["archived"])
            return send_json(self, 200, {"workspace": workspace, "active_id": manager.default_id()})
        workspace = manager.resolve(body.get("workspace_id"))
        folder = manager.folder(workspace)
        cancel_match = re.fullmatch(r"/api/semantic/jobs/([a-f0-9]{32})/cancel", path)
        if cancel_match:
            if not body.get("workspace_id"):
                raise ValueError("Cần chỉ rõ kho của lượt BGE-M3.")
            result = semantic_jobs().cancel(cancel_match[1], workspace["id"])
            return send_json(self, 200 if result else 404,
                             result or {"error": "Không tìm thấy lượt BGE-M3 trong kho này."})
        if path == "/api/analyze-diff":
            cid = str(body.get("change_id", "")).strip()
            pid = str(body.get("passage_id", "")).strip()
            instance = engine(folder)
            change = next((c for c in instance.changes if c["id"] == cid), None)
            passage = instance.by_id.get(pid)
            if change is None or passage is None:
                return send_json(self, 404, {"error": "Không tìm thấy quy định hoặc đoạn tài liệu để phân tích."})
            return send_json(self, 200, analyze_passage_diff(change, passage))
        if path == "/api/changes/extract-file":
            name = Path(str(body.get("name", ""))).name
            ext = Path(name).suffix.lower()
            if not name or ext not in SUPPORTED:
                raise ValueError("Chỉ hỗ trợ đọc tệp DOCX, TXT hoặc PDF.")
            content = base64.b64decode(body.get("data", ""), validate=True)
            if not content or len(content) > MAX_UPLOAD:
                raise ValueError("Tệp rỗng hoặc vượt quá 20 MB.")
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir) / ("rule" + ext)
                tmp_path.write_bytes(content)
                blocks = read_docx(tmp_path) if ext == ".docx" else read_pdf(tmp_path) if ext == ".pdf" else read_txt(tmp_path)
            lines = [text for kind, text in blocks if kind != "heading" or ext != ".pdf"]
            extracted = "\n".join(lines).strip()
            if not extracted:
                raise ValueError("Không đọc được văn bản từ tệp (PDF ảnh scan cần OCR trước).")
            return send_json(self, 200, {
                "filename": name,
                "suggested_title": Path(name).stem.replace("_", " ").replace("-", " ").strip()[:120],
                "text": extracted[:3800],
                "truncated": len(extracted) > 3800,
                "characters": len(extracted),
            })
        if path in ("/api/upload", "/api/ingest", "/api/label", "/api/changes/add", "/api/changes/delete"):
            semantic_jobs().assert_idle(workspace["id"])
        if path == "/api/changes/add":
            if workspace["kind"] != "company" or workspace.get("archived"):
                raise ValueError("Hãy chọn một kho công ty đang hoạt động để thêm quy định riêng.")
            title = str(body.get("display_name", "")).strip()[:140]
            new_text = str(body.get("new_text", "")).strip()[:4000]
            if len(title) < 3 or len(new_text) < 5:
                raise ValueError("Cần nhập tên chủ đề (tối thiểu 3 ký tự) và nội dung quy định mới.")
            old_text = str(body.get("old_text", "")).strip()[:4000] or "Quy định hiện hành trước khi cập nhật."
            change_query = str(body.get("change_query", "")).strip()[:2000] or (title + ": " + new_text[:400])
            domain_map = {
                "labor": "Lao động & Nhân sự",
                "tax_accounting": "Thuế, Kế toán & Hóa đơn",
                "data_cyber": "Dữ liệu & An toàn thông tin",
                "corporate": "Doanh nghiệp & Quản trị",
                "commerce_consumer": "Thương mại & Người tiêu dùng",
                "ip_contract": "Sở hữu trí tuệ & Hợp đồng",
                "safety_env": "ATVSLĐ, PCCC & Môi trường",
                "procurement_investment": "Đấu thầu, Mua sắm & Đầu tư",
                "custom": "Quy định tự thêm",
            }
            domain = str(body.get("domain", "custom")).strip()
            if domain not in domain_map:
                domain = "custom"
            src_url = str(body.get("source_url", "")).strip()[:500]
            if src_url and not src_url.startswith(("https://", "http://")):
                raise ValueError("Đường dẫn nguồn phải bắt đầu bằng http:// hoặc https://.")
            eff_date = str(body.get("effective_date", "")).strip() or datetime.now(timezone.utc).date().isoformat()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", eff_date):
                raise ValueError("Ngày hiệu lực cần theo định dạng YYYY-MM-DD.")
            new_row = {
                "id": "CUSTOM-" + uuid.uuid4().hex[:8].upper(),
                "domain": domain,
                "domain_label": domain_map[domain],
                "change_name": title,
                "display_name": title,
                "group_id": "CUSTOM-USER",
                "split": "pilot",
                "synthetic": True,
                "custom_user_rule": True,
                "old_locator": str(body.get("old_locator", "")).strip()[:120] or "Quy định cũ",
                "new_locator": str(body.get("new_locator", "")).strip()[:120] or "Quy định mới",
                "old_text": old_text,
                "new_text": new_text,
                "change_query": change_query,
                "source_url": src_url,
                "old_source_url": "",
                "effective_date": eff_date,
                "current_law_title": str(body.get("law_title", "")).strip()[:180] or "Quy định do người dùng tự thêm",
                "checked_on": datetime.now(timezone.utc).date().isoformat(),
                "review_note": "Quy định do người dùng tự thêm vào kho công ty.",
            }
            old_changes = read_jsonl(folder / "changes.jsonl") if (folder / "changes.jsonl").exists() else []
            changes = old_changes + [new_row]
            atomic_text(folder / "changes.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes))
            docs = read_jsonl(folder / "documents.jsonl") if (folder / "documents.jsonl").exists() else []
            if docs:
                store = get_store()
                store.sync(folder)
                labels = merge_labels(changes, docs, store.judgments(folder.name) or annotations(folder), docs, old_changes)
                save_annotations(folder, labels)
            ENGINE_CACHE.pop(str(folder.resolve()), None)
            get_store().signatures.pop(folder.name, None)
            get_store().sync(folder)
            return send_json(self, 200, {"saved": True, "change": new_row, "total": len(changes)})
        if path == "/api/changes/delete":
            if workspace["kind"] != "company" or workspace.get("archived"):
                raise ValueError("Chỉ xóa được quy định riêng trong kho công ty đang hoạt động.")
            cid = str(body.get("change_id", "")).strip()
            if not cid.startswith("CUSTOM-"):
                raise ValueError("Chỉ có thể xóa các quy định do người dùng tự thêm (mã CUSTOM-...).")
            old_changes = read_jsonl(folder / "changes.jsonl") if (folder / "changes.jsonl").exists() else []
            changes = [r for r in old_changes if r.get("id") != cid]
            if len(changes) == len(old_changes):
                return send_json(self, 404, {"error": "Không tìm thấy quy định riêng cần xóa."})
            atomic_text(folder / "changes.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes))
            docs = read_jsonl(folder / "documents.jsonl") if (folder / "documents.jsonl").exists() else []
            if docs:
                store = get_store()
                store.sync(folder)
                labels = merge_labels(changes, docs, store.judgments(folder.name) or annotations(folder), docs, old_changes)
                save_annotations(folder, labels)
            ENGINE_CACHE.pop(str(folder.resolve()), None)
            get_store().signatures.pop(folder.name, None)
            get_store().sync(folder)
            return send_json(self, 200, {"deleted": cid, "total": len(changes)})
        if path == "/api/upload":
            name = Path(str(body.get("name", ""))).name
            if not name or re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
                raise ValueError("Tên tệp không hợp lệ.")
            ext = Path(name).suffix.lower()
            if ext not in SUPPORTED:
                raise ValueError("Chỉ nhận DOCX, TXT hoặc PDF.")
            content = base64.b64decode(body.get("data", ""), validate=True)
            if not content or len(content) > MAX_UPLOAD:
                raise ValueError("Tệp rỗng hoặc vượt quá 20 MB.")
            private = manager.upload_folder(workspace)
            private.mkdir(parents=True, exist_ok=True)
            dest = private / name
            if dest.exists():
                if hashlib.sha256(dest.read_bytes()).digest() == hashlib.sha256(content).digest():
                    get_store().upsert_uploaded_file(folder.name, dest.name, content, dest.stat().st_mtime_ns, status="pending")
                    return send_json(self, 200, {"saved": dest.name, "duplicate": True, "workspace_id": workspace["id"]})
                dest = private / (dest.stem + "_" + uuid.uuid4().hex[:8] + ext)
            dest.write_bytes(content)
            meta = get_store().upsert_uploaded_file(folder.name, dest.name, content, dest.stat().st_mtime_ns, status="pending")
            return send_json(self, 200, {"saved": dest.name, "duplicate": False, "sha256": meta["sha256"], "workspace_id": workspace["id"]})
        if path == "/api/ingest":
            private = manager.upload_folder(workspace)
            store = get_store()
            store.sync(folder)
            prior = store.judgments(folder.name) or annotations(folder)
            result = ingest_documents(private, folder, PUBLIC if PUBLIC.exists() else DEMO, existing_annotations=prior)
            result["workspace_id"] = workspace["id"]
            store.signatures.pop(folder.name, None)
            store.sync(folder)
            return send_json(self, 200, result)
        if path == "/api/workspaces/load-samples":
            if workspace["kind"] != "company" or workspace.get("archived"):
                raise ValueError("Hãy tạo hoặc chọn một kho công ty đang hoạt động để nạp tài liệu mẫu.")
            semantic_jobs().assert_idle(workspace["id"])
            sample_dir = ROOT / "sample_test_docs"
            if not sample_dir.exists():
                raise ValueError("Không tìm thấy thư mục tài liệu mẫu sample_test_docs.")
            private = manager.upload_folder(workspace)
            private.mkdir(parents=True, exist_ok=True)
            store = get_store()
            copied = []
            for src in sorted(sample_dir.iterdir()):
                if src.is_file() and src.suffix.lower() in SUPPORTED and not src.name.startswith("05_"):
                    dest = private / src.name
                    raw = src.read_bytes()
                    if not dest.exists():
                        dest.write_bytes(raw)
                    store.upsert_uploaded_file(folder.name, dest.name, raw, dest.stat().st_mtime_ns, status="pending")
                    copied.append(src.name)
            if not copied:
                raise ValueError("Không có tệp tài liệu mẫu hợp lệ để nạp.")
            store.sync(folder)
            prior = store.judgments(folder.name) or annotations(folder)
            result = ingest_documents(private, folder, PUBLIC if PUBLIC.exists() else DEMO, existing_annotations=prior)
            result["workspace_id"] = workspace["id"]
            result["loaded_samples"] = copied
            store.signatures.pop(folder.name, None)
            store.sync(folder)
            return send_json(self, 200, result)
        if path == "/api/label":
            if folder == DEMO:
                raise ValueError("Bộ mô phỏng ở chế độ chỉ đọc.")
            cid, pid, kind = (str(body.get(k, "")) for k in ("change_id", "passage_id", "query_type"))
            label = str(body.get("label", ""))
            if label not in ("0", "1", "uncertain") or kind not in ("change", "verbatim"):
                raise ValueError("Cần nhãn 0, 1 hoặc uncertain và một kiểu truy vấn hợp lệ.")
            store = get_store()
            store.sync(folder)
            existing = store.get_judgment(folder.name, cid, pid, kind)
            if existing is None:
                return send_json(self, 404, {"error": "Không tìm thấy cặp nhãn trong kho đang mở."})
            run_id = str(body.get("review_id", ""))
            if run_id:
                run = store.review(run_id)
                snapshot = next((r for g in (run or {}).get("groups", [])
                                 if (g.get("change") or {}).get("id") == cid and g["query_type"] == kind
                                 for r in g["results"] if r["id"] == pid), None)
                current = engine(folder).by_id.get(pid)
                current_change = next((c for c in engine(folder).changes if c["id"] == cid), None)
                saved_change = next((g["change"] for g in (run or {}).get("groups", [])
                                     if (g.get("change") or {}).get("id") == cid), None)
                query_field = "new_text" if kind == "verbatim" else "change_query"
                if (not run or run["dataset"] != folder.name or not snapshot or not current
                        or current["text"] != snapshot["text"] or not current_change or not saved_change
                        or current_change.get(query_field) != saved_change.get(query_field)):
                    return send_json(self, 409, {"error": "Kho tài liệu đã thay đổi. Hãy chạy lại rà soát để sửa nhãn."})
            role = str(body.get("reviewer_role", "reviewer")).strip()
            is_approver = role == "approver"
            reason = str(body.get("reason", "")).strip()[:1000]
            annotator = "LEGAL_APPROVER" if is_approver else "WEB_USER"
            day = datetime.now(timezone.utc).date().isoformat()
            status = "legal_approved" if is_approver else "user_reviewed_pending_adjudication"
            saved_row = store.save_label(
                folder.name, cid, pid, kind, label, reason, annotator, day, status,
                reviewer_role="approver" if is_approver else "reviewer",
            )
            if run_id:
                store.update_review_label(run_id, cid, pid, kind, saved_row)
            return send_json(self, 200, {"saved": True, "annotation": saved_row})
        if path in ("/api/search", "/api/review"):
            method = body.get("method", "bm25")
            if method not in ("bm25", "hybrid"):
                raise ValueError("Phương pháp tìm kiếm không hợp lệ.")
            get_store().sync(folder)
            instance = engine(folder)
            if not instance.docs:
                raise ValueError("Kho công ty chưa có đoạn tài liệu. Hãy tải tệp và lập chỉ mục trước.")
            kind = body.get("query_type", "change")
            if kind not in ("change", "verbatim"):
                raise ValueError("Kiểu truy vấn không hợp lệ.")
            top_k = max(1, min(20, int(body.get("top_k", 5))))
            catalog = catalog_snapshot(ROOT, folder, instance.changes)
            if catalog["requires_refresh"]:
                raise ValueError("Danh mục pháp luật đã đến mốc cần cập nhật. Hãy cập nhật trước khi tạo lượt rà soát mới.")
            if workspace["kind"] == "company":
                intake = intake_state(manager.upload_folder(workspace), folder)
                if intake["pending"]:
                    raise ValueError("Có tệp chưa phân tích. Hãy xử lý tài liệu trước khi rà soát.")
                if intake["uploaded"] and not intake["indexed"]:
                    raise ValueError("Chưa đọc được tệp nào trong bộ tài liệu. Hãy kiểm tra lỗi nhập tệp.")
            if path == "/api/review":
                groups = instance.batch(kind, top_k, body.get("change_ids"))
                title = ("Rà soát nhóm đã chọn: " if body.get("change_ids") is not None else "Rà soát toàn bộ ")
                title += str(len(groups)) + " thay đổi"
                if method == "hybrid":
                    template = {**review_template(folder, title), "_top_k": top_k}
                    return send_json(self, 202, semantic_jobs().start(folder, groups, template,
                                     {"k1": instance.index.k1, "b": instance.index.b}))
                run = new_review(folder, groups, title)
                return send_json(self, 200, run)
            group = instance.search(str(body.get("change_id", "")), kind,
                                    str(body.get("query") or "").strip(), top_k)
            title = (group.get("change") or {}).get("display_name", "Truy vấn riêng")
            if method == "hybrid":
                template = {**review_template(folder, title), "_top_k": top_k}
                return send_json(self, 202, semantic_jobs().start(folder, [group], template,
                                 {"k1": instance.index.k1, "b": instance.index.b}))
            run = new_review(folder, [group], title)
            return send_json(self, 200, {**group, "mode": run["mode"], "review_id": run["id"],
                                        "dataset": run["dataset"], "dataset_note": run["dataset_note"],
                                        "run": run})
        return send_json(self, 404, {"error": "Không tìm thấy chức năng."})


def main():
    host = os.environ.get("LEGAL_REVIEW_HOST", "127.0.0.1")
    port = int(os.environ.get("LEGAL_REVIEW_PORT", "8000"))
    get_store().sync(active_data())
    print(f"Legal Review: http://{host}:{port} (local)")
    server = ThreadingHTTPServer((host, port), Handler)
    try:
        server.serve_forever()
    finally:
        for jobs in SEMANTIC_MANAGERS.values():
            jobs.close()
        server.server_close()


if __name__ == "__main__":
    main()

