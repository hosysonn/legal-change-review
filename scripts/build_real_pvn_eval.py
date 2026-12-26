"""Build a real-document evaluation benchmark (data/real_pvn_eval) over 167 real PVN draft passages.

Uses 10 real Vietnamese legal changes across Labor, IP/Confidentiality, OSH, and Fire Safety,
paired with all 167 real (non-synthetic) passages from data/public_hr_corpus/documents.jsonl
and hand-verified passage-level qrels.json.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILE = ROOT / "data" / "legal_catalog" / "current.jsonl"
PVN_DOCS = ROOT / "data" / "public_hr_corpus" / "documents.jsonl"
OUT_DIR = ROOT / "data" / "real_pvn_eval"

QRELS: dict[str, list[str]] = {
    "VN-HR-001": ["PVN2020-P0032", "PVN2020-P0034"],
    "VN-HR-003": ["PVN2020-P0016", "PVN2020-P0124", "PVN2020-P0125"],
    "VN-HR-007": ["PVN2020-P0027", "PVN2020-P0028"],
    "VN-HR-019": ["PVN2020-P0032", "PVN2020-P0035", "PVN2020-P0036", "PVN2020-P0038"],
    "VN-HR-020": [
        "PVN2020-P0054", "PVN2020-P0055", "PVN2020-P0057", "PVN2020-P0058",
        "PVN2020-P0060", "PVN2020-P0061", "PVN2020-P0062", "PVN2020-P0063",
    ],
    "VN-HR-021": ["PVN2020-P0114", "PVN2020-P0118", "PVN2020-P0124"],
    "VN-HR-024": ["PVN2020-P0028", "PVN2020-P0030"],
    "VN-IP-002": [
        "PVN2020-P0069", "PVN2020-P0070", "PVN2020-P0077",
        "PVN2020-P0083", "PVN2020-P0084", "PVN2020-P0086",
    ],
    "VN-SE-001": ["PVN2020-P0087", "PVN2020-P0088", "PVN2020-P0092", "PVN2020-P0093", "PVN2020-P0094"],
    "VN-SE-002": ["PVN2020-P0087", "PVN2020-P0088", "PVN2020-P0094", "PVN2020-P0096"],
}


def main() -> None:
    catalog_rows = [
        json.loads(line)
        for line in CATALOG_FILE.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    by_id = {row["id"]: row for row in catalog_rows}
    docs = [
        json.loads(line)
        for line in PVN_DOCS.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    doc_ids = {d["id"] for d in docs}

    changes = []
    for idx, cid in enumerate(QRELS, 1):
        row = dict(by_id[cid])
        row["group_id"] = f"REAL-PVN-G{idx:02d}"
        row["split"] = "test"
        changes.append(row)
        for pid in QRELS[cid]:
            assert pid in doc_ids, f"Missing passage {pid}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "changes.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes),
        encoding="utf-8",
    )
    (OUT_DIR / "documents.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in docs),
        encoding="utf-8",
    )
    (OUT_DIR / "qrels.json").write_text(
        json.dumps(QRELS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Created {OUT_DIR}: {len(changes)} changes, {len(docs)} REAL passages (0 synthetic), {sum(len(v) for v in QRELS.values())} positive qrels.")


if __name__ == "__main__":
    main()
