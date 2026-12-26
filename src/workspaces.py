"""Separate company datasets and retain built-in/legacy sources without moving files."""
from __future__ import annotations

import json
import re
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .review_service import atomic_text, save_annotations
from .catalog import load_master


class WorkspaceManager:
    def __init__(self, root, store, public, demo, legacy, private):
        self.root, self.store = root, store
        self.public, self.demo, self.legacy, self.private = public, demo, legacy, private
        self.datasets = root / "data" / "company_hr"
        self.uploads = root / "company_hr_docs"
        with store.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS company_workspaces(
                    workspace_id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
                    archived INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS app_settings(setting_key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            for folder, name, kind in ((public, "PVN · Kho minh họa", "public"),
                                       (demo, "Kho mô phỏng", "demo")):
                if (folder / "documents.jsonl").exists():
                    db.execute("INSERT OR IGNORE INTO company_workspaces VALUES(?,?,?,0,?)",
                               (folder.name, name, kind, self.now()))
            # Register existing user data in place. Never collect files from other companies.
            has_legacy = ((legacy / "documents.jsonl").exists() or
                          any(p.is_file() for p in private.rglob("*")))
            if has_legacy:
                if not (legacy / "changes.jsonl").exists():
                    source = next((p for p in (public, demo) if (p / "changes.jsonl").exists()), None)
                    if source:
                        atomic_text(legacy / "changes.jsonl", (source / "changes.jsonl").read_text(encoding="utf-8-sig"))
                if not (legacy / "documents.jsonl").exists():
                    atomic_text(legacy / "documents.jsonl", "")
                db.execute("INSERT OR IGNORE INTO company_workspaces VALUES(?,?,?,0,?)",
                           (legacy.name, "Kho nội bộ trước đây", "company", self.now()))

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def list(self):
        with self.store.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT workspace_id AS id,name,kind,archived,created_at FROM company_workspaces "
                "ORDER BY archived, CASE kind WHEN 'company' THEN 0 WHEN 'public' THEN 1 ELSE 2 END, created_at")]

    def get(self, workspace_id):
        return next((row for row in self.list() if row["id"] == workspace_id), None)

    def default_id(self):
        with self.store.connect() as db:
            row = db.execute("SELECT value FROM app_settings WHERE setting_key='active_workspace'").fetchone()
        if row:
            workspace = self.get(row["value"])
            if workspace and not workspace["archived"]:
                return workspace["id"]
        choices = [row for row in self.list() if not row["archived"]]
        if not choices:
            raise ValueError("Chưa có kho dữ liệu khả dụng.")
        return choices[0]["id"]

    def resolve(self, workspace_id=None, allow_archived=False):
        workspace = self.get(workspace_id or self.default_id())
        if not workspace:
            raise ValueError("Không tìm thấy kho tài liệu.")
        if workspace["archived"] and not allow_archived:
            raise ValueError("Kho đã lưu trữ. Hãy khôi phục trước khi sử dụng.")
        return workspace

    def folder(self, workspace):
        key = workspace["id"]
        for folder in (self.public, self.demo, self.legacy):
            if key == folder.name:
                return folder
        if not re.fullmatch(r"company_[0-9a-f]{32}", key):
            raise ValueError("Mã kho không hợp lệ.")
        return self.datasets / key

    def upload_folder(self, workspace):
        if workspace["kind"] != "company":
            raise ValueError("Kho minh họa chỉ dùng để thử. Hãy tạo hoặc chọn kho công ty để tải tài liệu.")
        return self.private if workspace["id"] == self.legacy.name else self.uploads / workspace["id"]

    def select(self, workspace_id):
        workspace = self.resolve(workspace_id)
        with self.store.connect() as db:
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('active_workspace',?)", (workspace["id"],))
        return workspace

    def create(self, name):
        name = " ".join(unicodedata.normalize("NFC", str(name)).split())
        if not name or len(name) > 100 or any(ord(char) < 32 for char in name):
            raise ValueError("Tên công ty cần từ 1 đến 100 ký tự.")
        if any(row["name"].casefold() == name.casefold() for row in self.list()):
            raise ValueError("Tên kho đã tồn tại. Hãy chọn kho cũ hoặc dùng tên khác.")
        workspace = {"id": "company_" + uuid.uuid4().hex, "name": name,
                     "kind": "company", "archived": 0, "created_at": self.now()}
        folder = self.folder(workspace)
        source = next((p for p in (self.public, self.demo, self.legacy)
                       if (p / "changes.jsonl").exists()), None)
        if source is None:
            raise ValueError("Chưa có danh mục thay đổi pháp luật.")
        master = load_master(self.root)
        changes_text = ("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in master[0])
                        if master else (source / "changes.jsonl").read_text(encoding="utf-8-sig"))
        atomic_text(folder / "changes.jsonl", changes_text)
        atomic_text(folder / "documents.jsonl", "")
        save_annotations(folder, [])
        atomic_text(folder / "dataset_card.json", json.dumps({
            "workspace_id": workspace["id"], "company_name": name, "passage_count": 0,
            "annotation_pair_count": 0, "qrels_present": False,
            "catalog_version": master[1]["version"] if master else "",
            "catalog_checked_on": master[1]["as_of"] if master else "",
            "legal_change_count": len(master[0]) if master else 0}, ensure_ascii=False, indent=2))
        with self.store.connect() as db:
            db.execute("INSERT INTO company_workspaces VALUES(?,?,?,?,?)",
                       (workspace["id"], name, "company", 0, workspace["created_at"]))
        self.select(workspace["id"])
        return workspace

    def archive(self, workspace_id, archived):
        workspace = self.resolve(workspace_id, allow_archived=True)
        if workspace["kind"] != "company":
            raise ValueError("Kho minh họa được giữ riêng và không cần lưu trữ.")
        with self.store.connect() as db:
            db.execute("UPDATE company_workspaces SET archived=? WHERE workspace_id=?",
                       (int(archived), workspace_id))
        return self.get(workspace_id)

