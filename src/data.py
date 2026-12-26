"""Dataset loading and validation; no third-party dependencies."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


def read_jsonl(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8-sig") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path.name}:{line_no}: JSON không hợp lệ: {error.msg}") from error
            if not isinstance(item, dict):
                raise ValueError(f"{path.name}:{line_no}: mỗi dòng phải là object")
            records.append(item)
    return records


def required_text(item: dict, fields: tuple[str, ...], label: str) -> None:
    for field in fields:
        if not isinstance(item.get(field), str) or not item[field].strip():
            raise ValueError(f"{label}: thiếu hoặc sai kiểu trường {field}")


def valid_date(value: object, label: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{label}: ngày phải có dạng YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label}: ngày không hợp lệ") from error


def validate(changes: list[dict], documents: list[dict], qrels: dict | None = None) -> None:
    for label, rows, fields in (
        ("changes", changes, ("id", "old_text", "new_text", "change_query")),
        ("documents", documents, ("id", "document_id", "title", "section", "text")),
    ):
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{label}: tập dữ liệu rỗng")
        ids = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"{label}: bản ghi phải là object")
            required_text(row, fields, label)
            if row["id"] in ids:
                raise ValueError(f"{label}: ID bị trùng: {row['id']}")
            ids.add(row["id"])
            if type(row.get("synthetic")) is not bool:
                raise ValueError(f"{row['id']}: synthetic phải là true hoặc false")
    group_splits = {}
    for change in changes:
        key = change["id"]
        if not change["synthetic"]:
            required_text(change, ("source_url", "old_source_url", "old_locator", "new_locator",
                                   "group_id", "verification_status"), key)
            for field in ("source_url", "old_source_url"):
                url = urlparse(change[field])
                if url.scheme not in ("https", "http") or not url.netloc:
                    raise ValueError(f"{key}: {field} phải là URL http(s)")
            valid_date(change.get("effective_date"), f"{key}.effective_date")
        split = change.get("split")
        if split is not None:
            if split not in ("pilot", "train", "dev", "test"):
                raise ValueError(f"{key}: split không hợp lệ")
            required_text(change, ("group_id",), key)
            group = change["group_id"]
            if group in group_splits and group_splits[group] != split:
                raise ValueError(f"{group}: nhóm sửa đổi xuất hiện ở nhiều split")
            group_splits[group] = split
    if qrels is None:
        return
    if not isinstance(qrels, dict) or set(qrels) != {row["id"] for row in changes}:
        raise ValueError("qrels phải có đúng một mục cho mỗi thay đổi")
    doc_ids = {row["id"] for row in documents}
    for key, relevant in qrels.items():
        # Legacy list qrels apply to every query type. Dict qrels let each query
        # type have its own relevance set (for example, new-law-only verbatim).
        per_query = relevant if isinstance(relevant, dict) else {"all": relevant}
        if not per_query or any(query_type not in ("all", "verbatim", "change")
                                for query_type in per_query):
            raise ValueError(f"qrels.{key}: query type khong hop le")
        for query_type, ids in per_query.items():
            if not isinstance(ids, list) or any(not isinstance(x, str) for x in ids):
                raise ValueError(f"qrels.{key}.{query_type}: nhan phai la danh sach ID")
            if len(ids) != len(set(ids)) or not set(ids) <= doc_ids:
                raise ValueError(f"qrels.{key}.{query_type}: ID khong ton tai hoac bi trung")


def load_dataset(folder: Path, require_qrels: bool = False):
    changes = read_jsonl(folder / "changes.jsonl")
    documents = read_jsonl(folder / "documents.jsonl")
    path = folder / "qrels.json"
    if require_qrels and not path.exists():
        raise ValueError("Đánh giá cần qrels.json; không tự suy diễn nhãn từ điểm tương đồng")
    qrels = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else None
    if path.exists() and not isinstance(qrels, dict):
        raise ValueError("qrels.json phải là object; không chấp nhận null hoặc danh sách")
    validate(changes, documents, qrels)
    return changes, documents, qrels
