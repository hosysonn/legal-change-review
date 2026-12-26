"""Build qrels from a completely labeled change-passage CSV."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .data import read_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Dataset directory")
    parser.add_argument("--pairs", type=Path, help="Annotation CSV; defaults to annotation_pairs.csv")
    parser.add_argument("--output", type=Path, help="qrels path; defaults to data/qrels.json")
    parser.add_argument("--force", action="store_true", help="Replace existing qrels")
    args = parser.parse_args()
    folder = args.data.resolve()
    changes = read_jsonl(folder / "changes.jsonl")
    documents = read_jsonl(folder / "documents.jsonl")
    pairs_path = args.pairs.resolve() if args.pairs else folder / "annotation_pairs.csv"
    output = args.output.resolve() if args.output else folder / "qrels.json"
    if not pairs_path.is_file():
        parser.error(f"Annotation CSV not found: {pairs_path}")
    if output.exists() and not args.force:
        parser.error(f"qrels exists; pass --force to replace: {output}")
    required = {"change_id", "passage_id", "label"}
    with pairs_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            parser.error("CSV must contain change_id, passage_id, label")
        rows = list(reader)
    change_ids = {row["id"] for row in changes}
    passage_ids = {row["id"] for row in documents}
    expected = {(change, passage) for change in change_ids for passage in passage_ids}
    observed = set()
    qrels = {change: [] for change in change_ids}
    blank = uncertain = 0
    invalid = []
    for line_no, row in enumerate(rows, 2):
        pair = (row.get("change_id", ""), row.get("passage_id", ""))
        if pair in observed:
            invalid.append(f"line {line_no}: duplicate pair {pair}")
            continue
        observed.add(pair)
        if pair not in expected:
            invalid.append(f"line {line_no}: unknown change/passage {pair}")
            continue
        label = (row.get("label") or "").strip().lower()
        if label in ("", "not_annotated"):
            blank += 1
        elif label == "uncertain":
            uncertain += 1
        elif label == "1":
            qrels[pair[0]].append(pair[1])
        elif label != "0":
            invalid.append(f"line {line_no}: label must be 0, 1, or uncertain; got {label!r}")
    missing = expected - observed
    if missing:
        invalid.append(f"missing {len(missing)} change-passage pairs; example: {next(iter(missing))}")
    extra = observed - expected
    if extra:
        invalid.append(f"found {len(extra)} unknown pairs")
    if blank or uncertain:
        invalid.append(f"unresolved labels: {blank} blank, {uncertain} uncertain")
    if invalid:
        parser.error("Cannot build qrels: " + "; ".join(invalid[:8]))
    for values in qrels.values():
        values.sort()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(qrels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Created qrels for {len(change_ids)} changes and {len(passage_ids)} passages from {len(rows)} fully labeled pairs: {output}")
    card_path = folder / "dataset_card.json"
    if card_path.exists():
        card = json.loads(card_path.read_text(encoding="utf-8-sig"))
        card["qrels_present"] = True
        card["annotation_pair_count"] = len(rows)
        card["passage_count"] = len(passage_ids)
        card["annotation_status"] = "qrels generated from fully labeled pairs; see CSV for annotator provenance and review status"
        card_path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
