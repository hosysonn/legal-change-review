"""Dataset snapshots, automatic candidates and review-preserving ingestion."""
from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .data import read_jsonl
from .ingest import SUPPORTED, passages_for
from .retrieval import BM25Index, contextual_rerank, tokenize
from .weak_label import make_rows

FIELDS = ["pair_id", "change_id", "query_type", "change_name", "passage_id",
          "document_id", "passage_title", "label", "confidence", "reason",
          "label_source", "annotator_id", "annotated_date", "adjudication_status"]


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def annotations(folder: Path) -> list[dict]:
    path = folder / "annotation_pairs.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save_annotations(folder: Path, rows: list[dict]) -> None:
    stream = io.StringIO(newline="")
    fields = list(dict.fromkeys(FIELDS + [key for row in rows for key in row]))
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    atomic_text(folder / "annotation_pairs.csv", "\ufeff" + stream.getvalue())


def reviewed(row: dict) -> bool:
    return (row.get("label_source") == "USER_REVIEW" or
            row.get("annotator_id") in ("WEB_USER", "LEGAL_APPROVER") or
            row.get("adjudication_status", "").startswith("user_reviewed") or
            row.get("adjudication_status") == "legal_approved")


def merge_labels(changes, docs, old_rows, old_docs, old_changes):
    """Keep user judgments only when both the passage and law query are unchanged."""
    previous_docs = {row["id"]: row for row in old_docs}
    previous_changes = {row["id"]: row for row in old_changes}
    manual = {(r["change_id"], r["passage_id"], r.get("query_type", "")): r
              for r in old_rows if reviewed(r)}
    output = make_rows(changes, docs)
    docs_by_id = {row["id"]: row for row in docs}
    changes_by_id = {row["id"]: row for row in changes}
    for row in output:
        cid, pid, kind = row["change_id"], row["passage_id"], row["query_type"]
        old = manual.get((cid, pid, kind)) or manual.get((cid, pid, ""))
        if not old:
            continue
        if previous_docs.get(pid, {}).get("text") != docs_by_id[pid]["text"]:
            continue
        field = "new_text" if kind == "verbatim" else "change_query"
        if previous_changes.get(cid, {}).get(field) != changes_by_id[cid].get(field):
            continue
        for key in ("label", "reason", "annotator_id", "annotated_date", "adjudication_status"):
            row[key] = old.get(key, "")
        row["label_source"] = "USER_REVIEW"
        row["confidence"] = ""
    return output



def intake_state(private: Path, folder: Path) -> dict:
    """Compare uploaded file versions with the last extraction, using metadata only."""
    path = folder / "ingestion_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    previous = {row["file"]: row for row in manifest.get("files", [])}
    files = []
    for file in sorted(p for p in private.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED):
        stat = file.stat()
        name = file.relative_to(private).as_posix()
        old = previous.get(name, {})
        same = old.get("bytes") == stat.st_size and old.get("modified_ns") == stat.st_mtime_ns
        files.append({"file": name, "bytes": stat.st_size,
                      "status": old.get("status", "pending") if same else "pending",
                      "passages": old.get("passages", 0) if same else 0,
                      "error": old.get("error", "") if same else ""})
    return {"files": files, "uploaded": len(files),
            "indexed": sum(row["status"] == "indexed" for row in files),
            "failed": sum(row["status"] == "failed" for row in files),
            "pending": sum(row["status"] == "pending" for row in files),
            "processed_at": manifest.get("processed_at", "")}


def ingest_documents(private: Path, folder: Path, fallback: Path, existing_annotations: list[dict] | None = None) -> dict:
    files = sorted(p for p in private.rglob("*")
                   if p.is_file() and p.suffix.lower() in SUPPORTED)
    if not files:
        raise ValueError("Chưa có tệp. Hãy chọn và lưu tài liệu trước.")
    docs, warnings, accepted, file_results = [], [], 0, []
    for file in files:
        stat = file.stat()
        item = {"file": file.relative_to(private).as_posix(),
                "bytes": stat.st_size, "modified_ns": stat.st_mtime_ns}
        try:
            extracted = passages_for(file, private, 1200)
            if not extracted:
                raise ValueError("Không đọc được văn bản; PDF scan cần OCR trước.")
            docs.extend(extracted)
            accepted += 1
            item.update(status="indexed", passages=len(extracted), error="")
        except Exception as error:
            item.update(status="failed", passages=0, error=str(error))
            warnings.append({"file": item["file"], "error": str(error)})
        file_results.append(item)
    manifest = {"processed_at": datetime.now(timezone.utc).isoformat(), "files": file_results}
    if not docs:
        atomic_text(folder / "ingestion_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        raise ValueError("Không trích xuất được văn bản từ các tệp. Kho hiện có được giữ nguyên. " +
                         "; ".join(w["file"] + ": " + w["error"] for w in warnings))
    old_changes = read_jsonl(folder / "changes.jsonl") if (folder / "changes.jsonl").exists() else []
    changes = old_changes or read_jsonl(fallback / "changes.jsonl")
    if not changes:
        raise ValueError("Chưa có danh mục thay đổi pháp luật.")
    old_docs = read_jsonl(folder / "documents.jsonl") if (folder / "documents.jsonl").exists() else []
    prior_rows = existing_annotations if existing_annotations is not None else annotations(folder)
    rows = merge_labels(changes, docs, prior_rows, old_docs, old_changes)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    # Recoverable local copy before any dataset file is replaced.
    for name in ("documents.jsonl", "annotation_pairs.csv", "dataset_card.json", "ingestion_manifest.json"):
        previous = folder / name
        if previous.exists():
            backup = folder / "backups" / stamp / name
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(previous.read_bytes())
    if not old_changes:
        atomic_text(folder / "changes.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes))
    atomic_text(folder / "documents.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in docs))
    save_annotations(folder, rows)
    card_path = folder / "dataset_card.json"
    card = json.loads(card_path.read_text(encoding="utf-8-sig")) if card_path.exists() else {}
    card.update(passage_count=len(docs), annotation_pair_count=len(rows), qrels_present=False,
                source_file_count=accepted,
                annotation_status="Machine suggestions; user corrections preserved when text is unchanged",
                weak_label_counts=dict(Counter(row["label"] for row in rows)),
                annotation_method="WEAK_LABELER_RULES_BM25_V2",
                confidence_semantics="Heuristic bands, not calibrated probabilities")
    atomic_text(card_path, json.dumps(card, ensure_ascii=False, indent=2) + "\n")
    atomic_text(folder / "ingestion_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return {"documents": len(docs), "files": accepted, "pairs": len(rows), "file_results": file_results,
            "preserved_reviews": sum(reviewed(r) for r in rows), "warnings": warnings,
            "mode": "real", "database": "SQLite"}


class ReviewEngine:
    def __init__(self, folder: Path, config: dict | None = None, store=None):
        self.folder = folder
        if store is not None:
            dataset = store.sync(folder)
            self.docs = store.documents(dataset)
            self.changes = store.changes(dataset)
            self.labels = store.judgments_map(dataset)
        else:
            self.docs = read_jsonl(folder / "documents.jsonl")
            self.changes = read_jsonl(folder / "changes.jsonl")
            self.labels = {(r["change_id"], r["passage_id"], r.get("query_type", "")): r
                           for r in annotations(folder)}
        self.by_id = {d["id"]: d for d in self.docs}
        cfg = config or {}
        self.index = BM25Index(self.docs, k1=float(cfg.get("k1", 1.2)), b=float(cfg.get("b", .75)))

    def search(self, change_id="", query_type="change", query="", top_k=5, *,
               ranking=None, score_details=None, score_method="BM25"):
        change = next((c for c in self.changes if c["id"] == change_id), None)
        custom = bool(query.strip())
        if not custom:
            if change is None:
                raise ValueError("Không tìm thấy thay đổi pháp luật.")
            query = change["new_text" if query_type == "verbatim" else "change_query"]
        if len(query) > 10000:
            raise ValueError("Truy vấn tối đa 10.000 ký tự.")
        query_terms = set(tokenize(query))
        results = []
        scored = contextual_rerank(query, self.docs, self.index.score(query)) if ranking is None else ranking
        for pid, score in scored:
            # UI should never present zero-signal passages as search matches.
            if score <= 0:
                continue
            doc = self.by_id[pid]
            result = {**doc, "rank": len(results) + 1, "score": round(score, 6),
                      "score_method": score_method}
            result.update((score_details or {}).get(pid, {}))
            result["matched_terms"] = sorted(query_terms & set(tokenize(doc["text"])))[:16]
            ann = None if custom else (self.labels.get((change_id, pid, query_type)) or
                                       self.labels.get((change_id, pid, "")))
            if ann:
                result.update(weak_label=ann.get("label", ""), weak_confidence=ann.get("confidence", ""),
                              weak_reason=ann.get("reason", ""),
                              label_source=ann.get("label_source") or ann.get("annotator_id", ""),
                              label_status=ann.get("adjudication_status", ""))
            if score_method == "RRF" and not (ann and reviewed(ann)):
                result["keyword_label"] = result.get("weak_label", "")
                if result.get("weak_label") != "1":
                    result.update(weak_label="uncertain", weak_confidence="",
                                  weak_reason="BM25 + BGE-M3 đề xuất đoạn này để đọc đối chiếu. "
                                              "Độ tương đồng ngữ nghĩa chưa phải xác nhận liên quan pháp lý.",
                                  label_source="SEMANTIC_CANDIDATE",
                                  label_status="machine_generated_not_human_reviewed")
            results.append(result)
            if len(results) >= top_k:
                break
        return {"query": query, "query_type": "custom" if custom else query_type,
                "change": None if custom else change, "results": results}

    def batch(self, query_type="change", top_k=5, change_ids=None):
        selected = self.changes
        if change_ids is not None:
            if (not isinstance(change_ids, list) or not change_ids or
                    any(not isinstance(key, str) or not key.strip() for key in change_ids)):
                raise ValueError("Hãy chọn ít nhất một thay đổi pháp luật hợp lệ.")
            if len(set(change_ids)) != len(change_ids):
                raise ValueError("Danh sách thay đổi bị trùng.")
            unknown = set(change_ids) - {c["id"] for c in self.changes}
            if unknown:
                raise ValueError("Thay đổi không thuộc danh mục của kho đang chọn.")
            selected = [c for c in self.changes if c["id"] in set(change_ids)]
        return [self.search(c["id"], query_type, "", top_k) for c in selected]

