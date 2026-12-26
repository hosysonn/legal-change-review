"""Run a reproducible 5-method offline retrieval benchmark across 3 datasets:
  1) data/multi_domain_eval (16 changes across 8 domains, 48 passages, k=5)
  2) data/real_pvn_eval (10 changes on 167 REAL PVN passages, k=5)
  3) data/pilot_hr (1 change, 12 passages, k=5)

Methods compared:
  - bm25: BM25 (Baseline)
  - bm25_contextual: BM25 + Contextual & Legal-Synonym Reranker
  - dense_bge_m3: Dense (BAAI/bge-m3)
  - hybrid_rrf: Hybrid BM25 + BGE-M3 (RRF)
  - contextual_hybrid_rerank: Contextual Retrieval (BGE-M3) + Hybrid RRF + Stage-2 Synonym Reranker
"""
from __future__ import annotations

import hashlib
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VENV_PACKAGES = ROOT / ".venv-neural" / "Lib" / "site-packages"
if VENV_PACKAGES.is_dir() and str(VENV_PACKAGES) not in sys.path:
    sys.path.append(str(VENV_PACKAGES))

from src.data import load_dataset
from src.evaluation import metrics_at_k
from src.retrieval import BM25Index, NeuralRetriever, contextual_rerank

NEURAL_CONFIG = ROOT / "data" / "neural_config.json"
OUT_FILE = ROOT / "artifacts" / "benchmark_4methods.json"


def evaluate_dataset(folder: Path, k: int, encoder_model: str, encoder_revision: str) -> dict:
    changes, documents, qrels = load_dataset(folder, require_qrels=True)
    bm25_idx = BM25Index(documents)

    t0 = perf_counter()
    neural = NeuralRetriever(
        documents,
        load_reranker=False,
        encoder_model=encoder_model,
        encoder_revision=encoder_revision,
        device="cpu",
        batch_size=4,
        max_length=512,
        cache_dir=ROOT / "data" / "neural_cache",
        threads=2,
        local_files_only=True,
        contextual=False,
    )
    neural_ctx = NeuralRetriever(
        documents,
        load_reranker=False,
        encoder_model=encoder_model,
        encoder_revision=encoder_revision,
        device="cpu",
        batch_size=4,
        max_length=512,
        cache_dir=ROOT / "data" / "neural_cache",
        threads=2,
        local_files_only=True,
        contextual=True,
    )
    setup_seconds = round(perf_counter() - t0, 3)

    def rank_bm25_contextual(query: str) -> list[str]:
        scored = bm25_idx.score(query)
        reranked = contextual_rerank(query, documents, scored, top_n=25)
        return [doc_id for doc_id, _ in reranked]

    rankers = {
        "bm25": ("BM25 (Baseline)", bm25_idx.rank),
        "bm25_contextual": ("BM25 + Synonym Rerank", rank_bm25_contextual),
        "dense_bge_m3": ("Dense (BAAI/bge-m3)", neural.rank_dense),
        "hybrid_rrf": ("Hybrid BM25 + BGE-M3 (RRF)", neural.rank_hybrid),
        "contextual_hybrid_rerank": ("Contextual RRF + Stage-2", neural_ctx.rank_hybrid_contextual),
    }

    summary = []
    for method_key, (method_label, fn) in rankers.items():
        for qtype, field in (("change", "change_query"), ("verbatim", "new_text")):
            recalls, mrrs, ndcgs, latencies = [], [], [], []
            per_domain: dict[str, list[dict]] = {}
            for ch in changes:
                rel = set(qrels[ch["id"]])
                ts = perf_counter()
                ranking = fn(ch[field])
                latencies.append((perf_counter() - ts) * 1000.0)
                m = metrics_at_k(ranking, rel, k)
                recalls.append(m[f"Recall@{k}"])
                mrrs.append(m[f"MRR@{k}"])
                ndcgs.append(m[f"nDCG@{k}"])
                dom = ch.get("domain_label") or ch.get("domain") or "labor"
                per_domain.setdefault(dom, []).append(m)
            summary.append({
                "method": method_key,
                "method_label": method_label,
                "query_type": qtype,
                "k": k,
                "queries": len(changes),
                f"Recall@{k}": round(statistics.mean(recalls), 4),
                f"MRR@{k}": round(statistics.mean(mrrs), 4),
                f"nDCG@{k}": round(statistics.mean(ndcgs), 4),
                "mean_latency_ms": round(statistics.mean(latencies), 2),
                "domain_recall": {
                    dom: round(statistics.mean(x[f"Recall@{k}"] for x in vals), 4)
                    for dom, vals in per_domain.items()
                },
            })

    return {
        "dataset": folder.name,
        "changes": len(changes),
        "documents": len(documents),
        "synthetic_documents": sum(1 for d in documents if d.get("synthetic")),
        "k": k,
        "setup_seconds": setup_seconds,
        "input_sha256": {
            name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            for name in ("changes.jsonl", "documents.jsonl", "qrels.json")
            if (folder / name).exists()
        },
        "summary": summary,
    }


def main() -> None:
    cfg = json.loads(NEURAL_CONFIG.read_text(encoding="utf-8-sig"))
    model = cfg["encoder_model"]
    rev = cfg["encoder_revision"]
    print(f"Running 5-method offline benchmark with {model} @ {rev[:10]}...")

    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "encoder_model": model,
        "encoder_revision": rev,
        "datasets": {},
    }
    for rel_path, k in (("data/multi_domain_eval", 5), ("data/real_pvn_eval", 5), ("data/pilot_hr", 5)):
        folder = ROOT / rel_path
        if not folder.exists():
            continue
        print(f"-> Evaluating {rel_path} (k={k})...")
        res = evaluate_dataset(folder, k, model, rev)
        results["datasets"][folder.name] = res
        for row in res["summary"]:
            if row["query_type"] == "change":
                print(
                    f"   [{row['method_label']:28s}] "
                    f"Recall@{k}={row[f'Recall@{k}']:.4f}  "
                    f"MRR@{k}={row[f'MRR@{k}']:.4f}  "
                    f"nDCG@{k}={row[f'nDCG@{k}']:.4f}  "
                    f"({row['mean_latency_ms']:.1f} ms/q)"
                )

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved benchmark artifact to {OUT_FILE}")


if __name__ == "__main__":
    main()
