"""SQLite-First 9-table relational storage for Legal Review Local (WAL mode)."""
from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .data import read_jsonl


class SQLiteStore:
    """Relational SQLite store with WAL concurrency, normalized columns and audit trail."""

    TABLES = (
        "company_workspaces",
        "app_settings",
        "uploaded_files",
        "legal_changes",
        "source_documents",
        "passages",
        "judgments",
        "label_audit_logs",
        "review_runs",
    )

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.signatures: dict[str, tuple] = {}
        self._versions: dict[str, int] = {}
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL;")
            db.execute("PRAGMA synchronous=NORMAL;")
            db.execute("PRAGMA foreign_keys=ON;")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS company_workspaces(
                    workspace_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    archived INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_settings(
                    setting_key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS uploaded_files(
                    dataset TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    sha256 TEXT NOT NULL DEFAULT '',
                    bytes INTEGER NOT NULL DEFAULT 0,
                    modified_ns INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'pending',
                    passages_count INTEGER NOT NULL DEFAULT 0,
                    error TEXT NOT NULL DEFAULT '',
                    uploaded_at TEXT NOT NULL DEFAULT '',
                    processed_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY(dataset, filename)
                );
                CREATE INDEX IF NOT EXISTS uploaded_files_status_idx ON uploaded_files(dataset, status);

                CREATE TABLE IF NOT EXISTS review_runs(
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    dataset TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS review_runs_created_idx ON review_runs(created_at DESC);

                CREATE TABLE IF NOT EXISTS legal_changes(
                    dataset TEXT NOT NULL,
                    change_id TEXT NOT NULL,
                    domain TEXT NOT NULL DEFAULT 'labor',
                    domain_label TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL DEFAULT '',
                    effective_date TEXT NOT NULL DEFAULT '',
                    is_custom INTEGER NOT NULL DEFAULT 0,
                    payload TEXT NOT NULL,
                    PRIMARY KEY(dataset, change_id)
                );

                CREATE TABLE IF NOT EXISTS source_documents(
                    dataset TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    source_file TEXT,
                    synthetic INTEGER NOT NULL,
                    PRIMARY KEY(dataset, document_id)
                );

                CREATE TABLE IF NOT EXISTS passages(
                    dataset TEXT NOT NULL,
                    passage_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    section TEXT NOT NULL,
                    text TEXT NOT NULL,
                    synthetic INTEGER NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY(dataset, passage_id),
                    FOREIGN KEY(dataset, document_id)
                        REFERENCES source_documents(dataset, document_id)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS passages_document_idx ON passages(dataset, document_id);

                CREATE TABLE IF NOT EXISTS judgments(
                    dataset TEXT NOT NULL,
                    change_id TEXT NOT NULL,
                    passage_id TEXT NOT NULL,
                    query_type TEXT NOT NULL DEFAULT '',
                    label TEXT,
                    confidence TEXT NOT NULL DEFAULT '',
                    reason TEXT,
                    label_source TEXT NOT NULL DEFAULT '',
                    annotator_id TEXT,
                    annotated_date TEXT,
                    status TEXT,
                    PRIMARY KEY(dataset, change_id, passage_id, query_type)
                );
                CREATE INDEX IF NOT EXISTS judgments_label_idx ON judgments(dataset, label);

                CREATE TABLE IF NOT EXISTS label_audit_logs(
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset TEXT NOT NULL,
                    change_id TEXT NOT NULL,
                    passage_id TEXT NOT NULL,
                    query_type TEXT NOT NULL DEFAULT '',
                    reviewer_role TEXT NOT NULL DEFAULT 'reviewer',
                    annotator_id TEXT NOT NULL DEFAULT '',
                    old_label TEXT NOT NULL DEFAULT '',
                    new_label TEXT NOT NULL DEFAULT '',
                    reason TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS label_audit_dataset_idx ON label_audit_logs(dataset, created_at DESC);
                """
            )
            self._migrate_schema(db)

    @staticmethod
    def _migrate_schema(db: sqlite3.Connection) -> None:
        """Non-destructive forward migrations for existing databases."""
        lc_cols = {row[1] for row in db.execute("PRAGMA table_info(legal_changes)")}
        for col, ddl in (
            ("domain", "TEXT NOT NULL DEFAULT 'labor'"),
            ("domain_label", "TEXT NOT NULL DEFAULT ''"),
            ("display_name", "TEXT NOT NULL DEFAULT ''"),
            ("effective_date", "TEXT NOT NULL DEFAULT ''"),
            ("is_custom", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col not in lc_cols:
                db.execute(f"ALTER TABLE legal_changes ADD COLUMN {col} {ddl}")
        db.execute("CREATE INDEX IF NOT EXISTS legal_changes_domain_idx ON legal_changes(dataset, domain)")

        j_cols = {row[1] for row in db.execute("PRAGMA table_info(judgments)")}
        if "query_type" not in j_cols:
            db.executescript(
                """
                CREATE TABLE judgments_v2(
                    dataset TEXT NOT NULL, change_id TEXT NOT NULL, passage_id TEXT NOT NULL,
                    query_type TEXT NOT NULL DEFAULT '', label TEXT,
                    confidence TEXT NOT NULL DEFAULT '', reason TEXT,
                    label_source TEXT NOT NULL DEFAULT '', annotator_id TEXT,
                    annotated_date TEXT, status TEXT,
                    PRIMARY KEY(dataset, change_id, passage_id, query_type)
                );
                INSERT INTO judgments_v2(dataset, change_id, passage_id, query_type, label, reason, annotator_id, annotated_date, status)
                SELECT dataset, change_id, passage_id, '', label, reason, annotator_id, annotated_date, status FROM judgments;
                DROP TABLE judgments;
                ALTER TABLE judgments_v2 RENAME TO judgments;
                CREATE INDEX IF NOT EXISTS judgments_label_idx ON judgments(dataset, label);
                """
            )
            j_cols = {row[1] for row in db.execute("PRAGMA table_info(judgments)")}
        for col, ddl in (
            ("confidence", "TEXT NOT NULL DEFAULT ''"),
            ("label_source", "TEXT NOT NULL DEFAULT ''"),
        ):
            if col not in j_cols:
                db.execute(f"ALTER TABLE judgments ADD COLUMN {col} {ddl}")
        db.execute("CREATE INDEX IF NOT EXISTS judgments_source_idx ON judgments(dataset, label_source, status)")

        # Backfill normalized columns on legal_changes when migrated from older schema
        rows = db.execute("SELECT dataset, change_id, payload FROM legal_changes WHERE display_name=''").fetchall()
        if rows:
            updates = []
            for r in rows:
                try:
                    p = json.loads(r["payload"])
                except Exception:
                    continue
                updates.append((
                    p.get("domain") or "labor",
                    p.get("domain_label") or "",
                    p.get("display_name") or p.get("change_name") or r["change_id"],
                    p.get("effective_date") or "",
                    1 if str(r["change_id"]).startswith("CUSTOM-") else 0,
                    r["dataset"],
                    r["change_id"],
                ))
            db.executemany(
                "UPDATE legal_changes SET domain=?, domain_label=?, display_name=?, effective_date=?, is_custom=? "
                "WHERE dataset=? AND change_id=?",
                updates,
            )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON;")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def bump(self, dataset: str) -> int:
        self._versions[dataset] = self._versions.get(dataset, 0) + 1
        return self._versions[dataset]

    def version(self, dataset: str) -> int:
        return self._versions.get(dataset, 0)

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _file_sig(folder: Path) -> tuple:
        names = ("changes.jsonl", "documents.jsonl", "annotation_pairs.csv", "ingestion_manifest.json")
        return tuple((folder / n).stat().st_mtime_ns if (folder / n).exists() else 0 for n in names)

    def sync(self, folder: Path) -> str:
        """Import or synchronize a dataset folder into SQLite tables atomically."""
        folder = folder.resolve()
        dataset = folder.name
        signature = self._file_sig(folder)
        if self.signatures.get(dataset) == signature:
            return dataset
        changes = read_jsonl(folder / "changes.jsonl") if (folder / "changes.jsonl").exists() else []
        docs = read_jsonl(folder / "documents.jsonl") if (folder / "documents.jsonl").exists() else []
        annotations = []
        pairs = folder / "annotation_pairs.csv"
        if pairs.exists():
            with pairs.open(encoding="utf-8-sig", newline="") as f:
                annotations = list(csv.DictReader(f))
        manifest_files = []
        manifest_path = folder / "ingestion_manifest.json"
        processed_at = ""
        if manifest_path.exists():
            try:
                m = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest_files = m.get("files", [])
                processed_at = m.get("processed_at", "")
            except Exception:
                pass

        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for table in ("judgments", "passages", "source_documents", "legal_changes"):
                db.execute(f"DELETE FROM {table} WHERE dataset=?", (dataset,))
            db.executemany(
                "INSERT INTO legal_changes(dataset, change_id, domain, domain_label, display_name, effective_date, is_custom, payload) "
                "VALUES(?,?,?,?,?,?,?,?)",
                [
                    (
                        dataset,
                        r["id"],
                        r.get("domain") or "labor",
                        r.get("domain_label") or "",
                        r.get("display_name") or r.get("change_name") or r["id"],
                        r.get("effective_date") or "",
                        1 if str(r["id"]).startswith("CUSTOM-") else 0,
                        json.dumps(r, ensure_ascii=False),
                    )
                    for r in changes
                ],
            )
            sources = {r["document_id"]: r for r in docs}
            db.executemany(
                "INSERT INTO source_documents(dataset, document_id, title, source_file, synthetic) VALUES(?,?,?,?,?)",
                [(dataset, k, v["title"], v.get("source_file"), int(v.get("synthetic", False))) for k, v in sources.items()],
            )
            db.executemany(
                "INSERT INTO passages(dataset, passage_id, document_id, section, text, synthetic, payload) VALUES(?,?,?,?,?,?,?)",
                [
                    (dataset, r["id"], r["document_id"], r["section"], r["text"], int(r.get("synthetic", False)), json.dumps(r, ensure_ascii=False))
                    for r in docs
                ],
            )
            db.executemany(
                "INSERT INTO judgments(dataset, change_id, passage_id, query_type, label, confidence, reason, label_source, annotator_id, annotated_date, status) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        dataset,
                        r["change_id"],
                        r["passage_id"],
                        r.get("query_type", ""),
                        r.get("label"),
                        r.get("confidence", ""),
                        r.get("reason"),
                        r.get("label_source", ""),
                        r.get("annotator_id"),
                        r.get("annotated_date"),
                        r.get("adjudication_status"),
                    )
                    for r in annotations
                ],
            )
            if manifest_files:
                for mf in manifest_files:
                    db.execute(
                        "INSERT INTO uploaded_files(dataset, filename, bytes, modified_ns, status, passages_count, error, processed_at) "
                        "VALUES(?,?,?,?,?,?,?,?) "
                        "ON CONFLICT(dataset, filename) DO UPDATE SET "
                        "bytes=excluded.bytes, modified_ns=excluded.modified_ns, status=excluded.status, "
                        "passages_count=excluded.passages_count, error=excluded.error, processed_at=excluded.processed_at",
                        (
                            dataset,
                            mf.get("file", ""),
                            int(mf.get("bytes", 0)),
                            int(mf.get("modified_ns", 0)),
                            mf.get("status", "pending"),
                            int(mf.get("passages", 0)),
                            mf.get("error", ""),
                            processed_at,
                        ),
                    )
        self.signatures[dataset] = signature
        self.bump(dataset)
        return dataset

    def has_dataset(self, dataset: str) -> bool:
        with self.connect() as db:
            row = db.execute("SELECT 1 FROM legal_changes WHERE dataset=? LIMIT 1", (dataset,)).fetchone()
            return row is not None

    def changes(self, dataset: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT payload FROM legal_changes WHERE dataset=? ORDER BY rowid", (dataset,)
            ).fetchall()
            return [json.loads(r["payload"]) for r in rows]

    def documents(self, dataset: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT payload FROM passages WHERE dataset=? ORDER BY passage_id", (dataset,)
            ).fetchall()
            return [json.loads(r["payload"]) for r in rows]

    def judgments(self, dataset: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT change_id, passage_id, query_type, label, confidence, reason, "
                "label_source, annotator_id, annotated_date, status AS adjudication_status "
                "FROM judgments WHERE dataset=?",
                (dataset,),
            ).fetchall()
            return [dict(r) for r in rows]

    def judgments_map(self, dataset: str) -> dict[tuple[str, str, str], dict]:
        return {(r["change_id"], r["passage_id"], r.get("query_type", "")): r for r in self.judgments(dataset)}

    def get_judgment(self, dataset: str, change_id: str, passage_id: str, query_type: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT change_id, passage_id, query_type, label, confidence, reason, "
                "label_source, annotator_id, annotated_date, status AS adjudication_status "
                "FROM judgments WHERE dataset=? AND change_id=? AND passage_id=? AND query_type IN (?, '') "
                "ORDER BY CASE WHEN query_type=? THEN 0 ELSE 1 END LIMIT 1",
                (dataset, change_id, passage_id, query_type, query_type),
            ).fetchone()
            return dict(row) if row else None

    def upsert_uploaded_file(
        self,
        dataset: str,
        filename: str,
        raw_bytes: bytes,
        modified_ns: int,
        status: str = "pending",
    ) -> dict:
        digest = hashlib.sha256(raw_bytes).hexdigest()
        now = self._now()
        with self.connect() as db:
            db.execute(
                "INSERT INTO uploaded_files(dataset, filename, sha256, bytes, modified_ns, status, passages_count, error, uploaded_at) "
                "VALUES(?,?,?,?,?,?,0,'',?) "
                "ON CONFLICT(dataset, filename) DO UPDATE SET "
                "sha256=excluded.sha256, bytes=excluded.bytes, modified_ns=excluded.modified_ns, "
                "status=excluded.status, uploaded_at=excluded.uploaded_at",
                (dataset, filename, digest, len(raw_bytes), modified_ns, status, now),
            )
        return {"filename": filename, "sha256": digest, "bytes": len(raw_bytes), "status": status}

    def uploaded_files(self, dataset: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT filename, sha256, bytes, status, passages_count, error, uploaded_at, processed_at "
                "FROM uploaded_files WHERE dataset=? ORDER BY filename",
                (dataset,),
            ).fetchall()
            return [dict(r) for r in rows]

    def save_label(
        self,
        dataset: str,
        change_id: str,
        passage_id: str,
        query_type: str,
        label: str,
        reason: str,
        annotator: str,
        day: str,
        status: str,
        reviewer_role: str = "reviewer",
    ) -> dict:
        """Atomically update judgment and append an immutable audit log entry."""
        now = self._now()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            prev = db.execute(
                "SELECT label, query_type FROM judgments WHERE dataset=? AND change_id=? AND passage_id=? AND query_type IN (?, '') "
                "ORDER BY CASE WHEN query_type=? THEN 0 ELSE 1 END LIMIT 1",
                (dataset, change_id, passage_id, query_type, query_type),
            ).fetchone()
            old_label = (prev["label"] or "") if prev else ""
            target_qt = prev["query_type"] if prev else query_type
            db.execute(
                "INSERT INTO judgments(dataset, change_id, passage_id, query_type, label, confidence, reason, label_source, annotator_id, annotated_date, status) "
                "VALUES(?,?,?,?,?,'',?,'USER_REVIEW',?,?,?) "
                "ON CONFLICT(dataset, change_id, passage_id, query_type) DO UPDATE SET "
                "label=excluded.label, confidence='', reason=excluded.reason, label_source='USER_REVIEW', "
                "annotator_id=excluded.annotator_id, annotated_date=excluded.annotated_date, status=excluded.status",
                (dataset, change_id, passage_id, target_qt, label, reason, annotator, day, status),
            )
            db.execute(
                "INSERT INTO label_audit_logs(dataset, change_id, passage_id, query_type, reviewer_role, annotator_id, old_label, new_label, reason, status, created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (dataset, change_id, passage_id, target_qt, reviewer_role, annotator, old_label, label, reason, status, now),
            )
        self.bump(dataset)
        return {
            "change_id": change_id,
            "passage_id": passage_id,
            "query_type": target_qt,
            "label": label,
            "confidence": "",
            "reason": reason,
            "label_source": "USER_REVIEW",
            "annotator_id": annotator,
            "annotated_date": day,
            "adjudication_status": status,
        }

    def audit_logs(self, dataset: str, limit: int = 25) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT audit_id, change_id, passage_id, query_type, reviewer_role, annotator_id, "
                "old_label, new_label, reason, status, created_at "
                "FROM label_audit_logs WHERE dataset=? ORDER BY audit_id DESC LIMIT ?",
                (dataset, max(1, min(200, int(limit)))),
            ).fetchall()
            return [dict(r) for r in rows]

    def stats(self, dataset: str | None = None) -> dict:
        """Return live SQLite engine status, 9-table row counts, and workspace audit trail."""
        with self.connect() as db:
            journal_mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            fk_on = bool(db.execute("PRAGMA foreign_keys").fetchone()[0])
            table_counts = {}
            for tbl in self.TABLES:
                table_counts[tbl] = db.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            ws_counts = {}
            if dataset:
                for tbl in ("uploaded_files", "legal_changes", "source_documents", "passages", "judgments", "label_audit_logs", "review_runs"):
                    ws_counts[tbl] = db.execute(f"SELECT COUNT(*) FROM {tbl} WHERE dataset=?", (dataset,)).fetchone()[0]
        return {
            "engine": "SQLite",
            "path": str(self.path.name),
            "size_bytes": self.path.stat().st_size if self.path.exists() else 0,
            "journal_mode": journal_mode,
            "foreign_keys": fk_on,
            "table_count": len(self.TABLES),
            "tables": table_counts,
            "workspace_dataset": dataset or "",
            "workspace_tables": ws_counts,
            "uploaded_files": self.uploaded_files(dataset) if dataset else [],
            "recent_audits": self.audit_logs(dataset, limit=15) if dataset else [],
        }

    def backup_bytes(self) -> bytes:
        """Create a WAL-safe, consistent online SQLite backup snapshot."""
        with tempfile.TemporaryDirectory() as tmpdir:
            dest_path = Path(tmpdir) / "backup.sqlite3"
            with self.connect() as src:
                dst = sqlite3.connect(dest_path)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            return dest_path.read_bytes()

    def analytics(self, dataset: str) -> dict:
        """Compute live 8-domain impact breakdown and 2-tier approval funnel from SQLite."""
        with self.connect() as db:
            total_passages = db.execute(
                "SELECT COUNT(*) FROM passages WHERE dataset=?", (dataset,)
            ).fetchone()[0]
            total_pairs = db.execute(
                "SELECT COUNT(*) FROM judgments WHERE dataset=?", (dataset,)
            ).fetchone()[0]
            relevant_pairs = db.execute(
                "SELECT COUNT(*) FROM judgments WHERE dataset=? AND label='1'", (dataset,)
            ).fetchone()[0]
            uncertain_pairs = db.execute(
                "SELECT COUNT(*) FROM judgments WHERE dataset=? AND label='uncertain'", (dataset,)
            ).fetchone()[0]
            tier1_reviewed = db.execute(
                "SELECT COUNT(*) FROM judgments WHERE dataset=? AND label_source='USER_REVIEW'", (dataset,)
            ).fetchone()[0]
            tier2_approved = db.execute(
                "SELECT COUNT(*) FROM judgments WHERE dataset=? AND label_source='USER_REVIEW' AND status='legal_approved'",
                (dataset,),
            ).fetchone()[0]
            domain_rows = db.execute(
                """
                SELECT
                    COALESCE(NULLIF(lc.domain, ''), 'labor') AS domain,
                    COALESCE(NULLIF(lc.domain_label, ''), 'Lao động & Nhân sự') AS domain_label,
                    COUNT(DISTINCT lc.change_id) AS topics,
                    SUM(CASE WHEN j.label = '1' THEN 1 ELSE 0 END) AS relevant,
                    SUM(CASE WHEN j.label = 'uncertain' THEN 1 ELSE 0 END) AS uncertain,
                    SUM(CASE WHEN j.label_source = 'USER_REVIEW' AND j.status = 'legal_approved' THEN 1 ELSE 0 END) AS approved
                FROM legal_changes lc
                LEFT JOIN judgments j
                    ON j.dataset = lc.dataset AND j.change_id = lc.change_id
                WHERE lc.dataset = ?
                GROUP BY domain, domain_label
                ORDER BY (relevant + uncertain) DESC, topics DESC, domain_label ASC
                """,
                (dataset,),
            ).fetchall()
        return {
            "dataset": dataset,
            "funnel": {
                "total_passages": total_passages,
                "total_pairs": total_pairs,
                "flagged_pairs": relevant_pairs + uncertain_pairs,
                "relevant_pairs": relevant_pairs,
                "uncertain_pairs": uncertain_pairs,
                "tier1_reviewed": tier1_reviewed,
                "tier2_approved": tier2_approved,
            },
            "domains": [
                {
                    "domain": r["domain"],
                    "domain_label": r["domain_label"],
                    "topics": int(r["topics"] or 0),
                    "relevant": int(r["relevant"] or 0),
                    "uncertain": int(r["uncertain"] or 0),
                    "approved": int(r["approved"] or 0),
                }
                for r in domain_rows
            ],
        }

    def save_review(self, run: dict) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO review_runs VALUES(?,?,?,?,?)",
                (run["id"], run["created_at"], run["dataset"], run["title"], json.dumps(run, ensure_ascii=False)),
            )

    def review(self, run_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT payload FROM review_runs WHERE run_id=?", (run_id,)).fetchone()
            return json.loads(row["payload"]) if row else None

    def reviews(self, dataset: str | None = None) -> list[dict]:
        with self.connect() as db:
            where = " WHERE dataset=?" if dataset is not None else ""
            rows = db.execute(
                "SELECT run_id AS id, created_at, dataset, title, payload FROM review_runs"
                + where
                + " ORDER BY created_at DESC LIMIT 30",
                (dataset,) if dataset is not None else (),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                payload = json.loads(item.pop("payload"))
                item["workspace_id"] = payload.get("workspace_id", item["dataset"])
                item["workspace_name"] = payload.get("workspace_name", item["dataset"])
                result.append(item)
            return result

    def update_review_label(self, run_id: str, change_id: str, passage_id: str, query_type: str, annotation: dict) -> None:
        run = self.review(run_id)
        if not run:
            return
        for group in run["groups"]:
            if (group.get("change") or {}).get("id") != change_id or group["query_type"] != query_type:
                continue
            for row in group["results"]:
                if row["id"] == passage_id:
                    row.update(
                        weak_label=annotation["label"],
                        weak_reason=annotation["reason"],
                        weak_confidence="",
                        label_source="USER_REVIEW",
                        label_status=annotation["adjudication_status"],
                    )
        self.save_review(run)
