"""One model, one review, then process exit. Invoked only by SemanticJobs."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import threading
import time
from pathlib import Path


def monitor_parent(pid):
    """Exit even if the Windows HTTP server is forcibly stopped."""
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        kernel.WaitForSingleObject.restype = ctypes.c_ulong
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if not handle:
            os._exit(3)
        result = kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
        kernel.CloseHandle(handle)
        if result == 0:
            os._exit(3)
    else:
        while True:
            if os.getppid() != pid:
                os._exit(3)
            time.sleep(1)


def peak_memory():
    if os.name != "nt":
        return None
    try:
        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t) for name in ("PeakWorkingSetSize", "WorkingSetSize",
                 "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                 "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        data = Counters()
        data.cb = ctypes.sizeof(data)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(data), data.cb):
            return round(data.PeakWorkingSetSize / (1024 ** 2), 1)
    except (OSError, AttributeError):
        pass
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--parent-pid", type=int, required=True)
    parser.add_argument("--site-packages", required=True)
    args = parser.parse_args()
    threading.Thread(target=monitor_parent, args=(args.parent_pid,), daemon=True).start()
    sys.path.insert(0, args.site_packages)
    from .semantic_jobs import write_json
    directory = args.job_dir
    started = time.perf_counter()

    def progress(stage, done=0, total=0):
        write_json(directory / "progress.json", {"stage": stage, "done": done, "total": total,
                   "elapsed_seconds": round(time.perf_counter() - started, 1)})

    try:
        request = json.loads((directory / "request.json").read_text(encoding="utf-8"))
        progress("loading")
        from .review_service import ReviewEngine
        from .retrieval import NeuralRetriever
        config = request["runtime"]
        engine = ReviewEngine(directory / "snapshot", request["bm25_config"])
        retriever = NeuralRetriever(
            engine.docs, load_reranker=False, encoder_model=config["model"],
            encoder_revision=config["revision"], device="cpu", batch_size=config["batch_size"],
            max_length=config["max_length"], threads=config["threads"],
            cache_dir=Path(request["cache_dir"]), local_files_only=True,
            bm25_k1=engine.index.k1, bm25_b=engine.index.b,
            progress=lambda done, total: progress("indexing", done, total))
        indexed = time.perf_counter()
        queries = request["queries"]
        groups = []
        progress("searching", 0, len(queries))
        for i, item in enumerate(queries):
            query = item["query"]
            ranking, evidence = retriever.score_hybrid(query)
            change = item["change"]
            group = engine.search(change["id"] if change else "", item["query_type"],
                                  query if item["query_type"] == "custom" else "",
                                  request["top_k"], ranking=ranking, score_details=evidence,
                                  score_method="RRF")
            group["change"] = change
            groups.append(group)
            progress("searching", i + 1, len(queries))
        runtime = {**retriever.runtime_info, "fusion": {"method": "RRF", "k": 60, "candidate_count_per_method": 50},
                   "setup_seconds": round(indexed - started, 3),
                   "search_seconds": round(time.perf_counter() - indexed, 3),
                   "total_seconds": round(time.perf_counter() - started, 3),
                   "peak_working_set_mb": peak_memory(),
                   "lifecycle": "one_review_per_process", "offline": True,
                   "truncation_note": "Mỗi đoạn và truy vấn được mã hóa tối đa " + str(config["max_length"]) + " token của bộ mã hóa; phần vượt giới hạn không tham gia điểm ngữ nghĩa.",
                   "scores_note": "RRF là điểm hợp nhất thứ hạng; dense_score là cosine. Cả hai không phải xác suất liên quan hoặc kết luận tuân thủ."}
        write_json(directory / "output.json", {"groups": groups, "runtime": runtime})
        progress("finishing", len(queries), len(queries))
    except Exception as error:
        write_json(directory / "error.json", {"error": "BGE-M3 không hoàn tất: " + str(error)[:1500]})
        raise


if __name__ == "__main__":
    main()
