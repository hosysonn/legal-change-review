"""Reproducible retrieval experiments and inspectable review reports."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import importlib.metadata
import json
import platform
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from .data import load_dataset, read_jsonl, validate
from .evaluation import metrics_at_k, recall_at_k, reciprocal_rank_at_k
from .retrieval import BM25Index, NeuralRetriever

ROOT = Path(__file__).resolve().parents[1]
QUERY_FIELDS = {"verbatim": "new_text", "change": "change_query"}
METHOD_NAMES = {"bm25": "BM25", "dense": "BGE-M3", "hybrid": "BM25 + BGE-M3 (RRF)",
                "reranker": "RRF + reranker"}


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Giá trị phải > 0")
    return number


def write_report(folder: Path, report: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    rows = report["summary"]
    if rows:
        with (folder / "summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    esc = lambda value: html.escape(str(value))
    pieces = ['<!doctype html><html lang="vi"><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width,initial-scale=1">'
              '<title>Rà soát thay đổi quy định</title><style>'
              'body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:0 24px;'
              'color:#172b3a;background:#f6f8fa}article,details{background:white;padding:20px;'
              'margin:16px 0;border:1px solid #ccd7df;border-radius:10px}'
              'table{border-collapse:collapse;width:100%;background:white}'
              'th,td{padding:10px;border:1px solid #ccd7df;text-align:left}'
              'blockquote{border-left:4px solid #258078;padding-left:16px;white-space:pre-wrap}'
              'summary{cursor:pointer;font-weight:600}.note{color:#5b5960}a{color:#006b77}'
              '</style><body><h1>Rà soát thay đổi quy định</h1>',
              '<p>Xếp hạng đoạn cần người dùng xem xét. Nhãn liên quan không phải nhãn vi phạm.</p>',
              f'<p class="note">{esc(report["dataset_note"])}</p>',
              f'<p>Chế độ: {esc(report["mode"])} · Split: {esc(report["split"])} · '
              f'{report["change_count"]} thay đổi · {report["document_count"]} đoạn</p>']
    if rows:
        pieces.append("<h2>Kết quả đánh giá</h2><table><tr>")
        pieces.extend(f"<th>{esc(key)}</th>" for key in rows[0])
        pieces.append("</tr>")
        for row in rows:
            pieces.append("<tr>" + "".join(
                f"<td>{value:.4f}</td>" if isinstance(value, float) else f"<td>{esc(value)}</td>"
                for value in row.values()) + "</tr>")
        pieces.append("</table>")
    for change in report["changes"]:
        pieces.append(f'<article><h2>{esc(change["id"])}</h2>'
                      f'<p><b>Trước:</b> {esc(change["old_text"])}</p>'
                      f'<p><b>Sau:</b> {esc(change["new_text"])}</p>'
                      f'<p><b>Truy vấn thay đổi:</b> {esc(change["change_query"])}</p>')
        for key in ("old_locator", "new_locator", "effective_date", "verification_status"):
            if change.get(key):
                pieces.append(f"<p>{esc(key)}: {esc(change[key])}</p>")
        for key in ("old_source_url", "source_url"):
            url = change.get(key, "")
            if isinstance(url, str) and url.startswith(("https://", "http://")):
                pieces.append(f'<p><a href="{esc(url)}">{esc(key)}</a></p>')
        for run in report["runs"]:
            if run["change_id"] != change["id"]:
                continue
            pieces.append(f'<details open><summary>{esc(run["method"])} · '
                          f'{esc(run["query_type"])} · {run["latency_ms"]:.2f} ms</summary>')
            if run["metrics"] is not None:
                pieces.append(f'<p>Chỉ số: {esc(run["metrics"])}</p>'
                              f'<p>Đoạn liên quan thiếu trong top-k: {esc(run["missed_relevant_ids"])}</p>')
            for hit in run["hits"]:
                label = ("Chưa có nhãn" if hit["relevant"] is None else
                         "Nhãn liên quan" if hit["relevant"] else "Nhãn không liên quan")
                pieces.append(f'<h3>{hit["rank"]}. {esc(hit["id"])} · {esc(hit["title"])} '
                              f'§{esc(hit["section"])}</h3><p>{label}</p>'
                              f'<blockquote>{esc(hit["text"])}</blockquote>')
            pieces.append("</details>")
        pieces.append("</article>")
    pieces.append('<p class="note">Thời gian truy vấn không gồm nạp mô hình/lập chỉ mục. '
                  'Mỗi phương pháp được đo một lần cho mỗi truy vấn; đây chưa phải benchmark độ trễ.</p>'
                  "</body></html>")
    (folder / "review.html").write_text("\n".join(pieces), encoding="utf-8")


def run(args) -> dict | None:
    changes, documents, qrels = load_dataset(args.data, require_qrels=args.mode == "evaluate")
    if args.split != "all":
        changes = [row for row in changes if row.get("split") == args.split]
        if not changes:
            raise ValueError(f"Không có truy vấn thuộc split {args.split}")
    if args.mode == "validate":
        print(f"Dữ liệu hợp lệ: {len(changes)} thay đổi, {len(documents)} đoạn, "
              f"qrels={'có' if qrels is not None else 'chưa có'}. "
              "Kiểm tra cấu trúc không xác nhận tính đúng của nội dung pháp luật.")
        return None
    methods = args.methods or (["bm25", "dense", "hybrid", "reranker"] if args.neural else ["bm25"])
    methods = list(dict.fromkeys(methods))
    started = perf_counter()
    bm25_index = BM25Index(documents)
    neural = None
    if any(method != "bm25" for method in methods):
        neural = NeuralRetriever(
            documents, load_reranker="reranker" in methods, encoder_model=args.encoder_model,
            reranker_model=args.reranker_model, encoder_revision=args.encoder_revision,
            reranker_revision=args.reranker_revision, device=args.device,
            batch_size=args.batch_size, max_length=args.max_length,
        )
    setup_seconds = perf_counter() - started
    rankers = {"bm25": bm25_index.rank}
    if neural:
        rankers.update(dense=neural.rank_dense, hybrid=neural.rank_hybrid,
                       reranker=lambda query: neural.rank(query, args.candidates))
    by_id = {doc["id"]: doc for doc in documents}
    synthetic_changes = sum(row["synthetic"] for row in changes)
    synthetic_documents = sum(row["synthetic"] for row in documents)
    note = (f"{synthetic_changes}/{len(changes)} thay đổi giả định; "
            f"{synthetic_documents}/{len(documents)} đoạn mô phỏng. "
            "Kết quả thí điểm không chứng minh khả năng khái quát; nhãn cần được kiểm tra độc lập.")
    report = {
        "schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode, "split": args.split, "k": args.k, "methods": methods,
        "change_count": len(changes), "document_count": len(documents),
        "dataset_note": note, "setup_seconds": setup_seconds,
        "changes": changes, "runs": [], "summary": [],
        "reproducibility": {
            "python": platform.python_version(), "platform": platform.platform(),
            "input_sha256": {name: hashlib.sha256((args.data / name).read_bytes()).hexdigest()
                             for name in ("changes.jsonl", "documents.jsonl", "qrels.json")
                             if (args.data / name).exists()},
            "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in sorted((ROOT / "src").glob("*.py"))},
            "parameters": {key: str(value) if isinstance(value, Path) else value
                           for key, value in vars(args).items()},
            "packages": {},
            "neural_revision_note": "Dùng --encoder-revision và --reranker-revision với commit "
                                    "Hugging Face để cố định trọng số; mặc định chưa khóa revision.",
            "latency_note": "One pass per method/query; excludes setup; hybrid includes BM25+dense; "
                            "reranker includes hybrid+cross-encoder. No query embedding cache.",
        },
    }
    if neural:
        for name in ("numpy", "sentence-transformers", "torch", "transformers"):
            try:
                report["reproducibility"]["packages"][name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                pass
    print(note)
    for change in changes:
        if args.mode == "compare":
            print(f"\n{change['id']} | cũ: {change['old_text']}\n  mới: {change['new_text']}")
        for method in methods:
            for query_type, field in QUERY_FIELDS.items():
                start = perf_counter()
                ranking = rankers[method](change[field])
                elapsed = (perf_counter() - start) * 1000
                relevant = set(qrels[change["id"]]) if qrels is not None else None
                metrics = metrics_at_k(ranking, relevant, args.k) if relevant is not None else None
                hits = [{"rank": rank, **by_id[key],
                         "relevant": key in relevant if relevant is not None else None}
                        for rank, key in enumerate(ranking[:args.k], 1)]
                report["runs"].append({
                    "change_id": change["id"], "method": method, "query_type": query_type,
                    "query": change[field], "latency_ms": elapsed, "ranking": ranking,
                    "metrics": metrics, "hits": hits,
                    "missed_relevant_ids": sorted(relevant - set(ranking[:args.k]))
                    if relevant is not None else None,
                })
                if args.mode == "compare":
                    print(f"  {METHOD_NAMES[method]} / {query_type}:")
                    for hit in hits:
                        print(f"    {hit['rank']}. {hit['id']} | {hit['title']} "
                              f"§{hit['section']}: {hit['text']}")
    if qrels is not None:
        for method in methods:
            for query_type in QUERY_FIELDS:
                runs = [r for r in report["runs"] if r["method"] == method and
                        r["query_type"] == query_type]
                eligible = [r for r in runs if r["metrics"][f"Recall@{args.k}"] is not None]
                row = {"method": method, "query_type": query_type, "k": args.k,
                       "evaluated_queries": len(eligible), "no_relevant_queries": len(runs) - len(eligible)}
                for metric in (f"Recall@{args.k}", f"MRR@{args.k}", f"nDCG@{args.k}"):
                    row[metric] = (statistics.mean(r["metrics"][metric] for r in eligible)
                                   if eligible else None)
                row["mean_latency_ms"] = statistics.mean(r["latency_ms"] for r in runs)
                report["summary"].append(row)
                if args.mode == "evaluate":
                    print(json.dumps(row, ensure_ascii=False))
    if args.output:
        protected = {args.data.resolve(), (ROOT / "src").resolve()}
        output = args.output.resolve()
        if output in protected:
            raise ValueError("Chọn thư mục báo cáo riêng, ví dụ artifacts/pilot")
        write_report(output, report)
        print(f"\nĐã xuất báo cáo: {output / 'review.html'}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["compare", "evaluate", "validate"], default="compare")
    parser.add_argument("--neural", action="store_true", help="Bật cả 4 phương pháp nếu không chỉ định --methods")
    parser.add_argument("--methods", nargs="+", choices=list(METHOD_NAMES))
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--split", choices=["all", "pilot", "train", "dev", "test"], default="all")
    parser.add_argument("--k", type=positive, default=3)
    parser.add_argument("--candidates", type=positive, default=10)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--encoder-model", default="BAAI/bge-m3")
    parser.add_argument("--reranker-model", default="BAAI/bge-reranker-v2-m3")
    parser.add_argument("--encoder-revision")
    parser.add_argument("--reranker-revision")
    parser.add_argument("--device", help="cpu, cuda, ...")
    parser.add_argument("--batch-size", type=positive, default=8)
    parser.add_argument("--max-length", type=positive, default=512)
    args = parser.parse_args()
    try:
        run(args)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"Lỗi: {error}\n")


if __name__ == "__main__":
    main()

