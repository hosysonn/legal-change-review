"""Versioned legal reference snapshots and review-preserving catalog upgrades."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .data import read_jsonl, validate
from .review_service import annotations, atomic_text, merge_labels, reviewed, save_annotations


def load_master(root: Path):
    folder = root / "data" / "legal_catalog"
    if not (folder / "current.jsonl").exists():
        return None
    rows = read_jsonl(folder / "current.jsonl")
    metadata = json.loads((folder / "catalog.json").read_text(encoding="utf-8"))
    dummy = [{"id": "CHECK", "document_id": "CHECK", "title": "Check", "section": "Check",
              "text": "Check", "synthetic": True}]
    validate(rows, dummy)
    if len(rows) != metadata["category_count"]:
        raise ValueError("Số danh mục không khớp thông tin phiên bản.")
    for row in rows:
        if (row.get("catalog_version") != metadata["version"] or
                row.get("checked_on") != metadata["as_of"] or
                row["effective_date"] > metadata["as_of"]):
            raise ValueError("Danh mục chứa phiên bản hoặc ngày áp dụng không hợp lệ.")
    return rows, metadata


def snapshot(root: Path, folder: Path, changes=None, today=None):
    rows = read_jsonl(folder / "changes.jsonl") if changes is None else changes
    path = folder / "dataset_card.json"
    card = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    master = load_master(root)
    if not master or card.get("catalog_version") != master[1]["version"]:
        return {"mode": "historical", "count": len(rows), "as_of": None,
                "scope": "Danh mục nghiên cứu lịch sử của kho này; chưa được cập nhật theo danh mục hiện tại.",
                "upcoming": [], "requires_refresh": False}
    metadata = master[1]
    current = today or datetime.now(timezone(timedelta(hours=7))).date().isoformat()
    return {**metadata, "mode": "source_checked_snapshot", "count": len(rows),
            "requires_refresh": current >= metadata["next_refresh_before"]}


def apply_to_dataset(root: Path, folder: Path) -> dict:
    """Upgrade an app corpus. Benchmarks with qrels must stay frozen."""
    master = load_master(root)
    if master is None:
        raise ValueError("Chưa có danh mục pháp luật nguồn.")
    if (folder / "qrels.json").exists():
        raise ValueError("Kho có qrels được giữ nguyên để tái lập thí nghiệm.")
    current, metadata = master
    old_changes = read_jsonl(folder / "changes.jsonl")
    docs = read_jsonl(folder / "documents.jsonl")
    old_rows = annotations(folder)
    managed = {row["id"] for row in current}
    # Retain user-defined categories outside the managed catalog.
    changes = current + [row for row in old_changes if row["id"] not in managed]
    labels = merge_labels(changes, docs, old_rows, docs, old_changes)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = folder / "backups" / ("catalog_" + stamp)
    for name in ("changes.jsonl", "annotation_pairs.csv", "dataset_card.json"):
        source = folder / name
        if source.exists():
            target = backup / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
    card_file = folder / "dataset_card.json"
    card = json.loads(card_file.read_text(encoding="utf-8-sig")) if card_file.exists() else {}
    atomic_text(folder / "changes.jsonl", "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in changes))
    save_annotations(folder, labels)
    card.update(catalog_version=metadata["version"], catalog_checked_on=metadata["as_of"],
                legal_change_count=len(changes), annotation_pair_count=len(labels),
                weak_label_counts=dict(Counter(row["label"] for row in labels)),
                annotation_status="Weak suggestions; unchanged user reviews preserved",
                qrels_present=False)
    if "limitations" in card:
        card["limitations"] = [line for line in card["limitations"]
                               if "eight legal changes" not in line.lower()]
        card["limitations"].append(metadata["scope"])
    atomic_text(card_file, json.dumps(card, ensure_ascii=False, indent=2))
    return {"dataset": folder.name, "categories": len(changes), "pairs": len(labels),
            "preserved_reviews": sum(reviewed(row) for row in labels),
            "backup": str(backup)}

