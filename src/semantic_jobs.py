"""On-demand neural workers. The HTTP server never imports torch or holds a model."""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import tempfile
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

METHOD = "BM25 + BGE-M3 (RRF)"
INPUT_FILES = ("documents.jsonl", "changes.jsonl", "annotation_pairs.csv")
TERMINAL = {"completed", "failed", "cancelled"}


def fingerprint(folder):
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            if (folder / name).exists() else None for name in INPUT_FILES}


def write_json(path, value):
    # Windows readers may briefly deny delete/replace sharing. Retry after the
    # reader closes its handle, keeping the previous complete JSON readable.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".tmp",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False)
        for attempt in range(40):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if attempt == 39:
                    raise
                time.sleep(min(.01 * (attempt + 1), .1))
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


class SemanticJobs:
    def __init__(self, data_root, runtime_root, store, guard, *, timeout=900):
        self.root, self.runtime_root = Path(data_root), Path(runtime_root)
        self.store, self.guard = store, guard
        self.timeout = timeout
        self.lock = threading.RLock()
        self.jobs = {}
        atexit.register(self.close)

    def runtime(self):
        """Filesystem-only readiness check; do not import neural libraries."""
        config_path = self.runtime_root / "data/neural_config.json"
        try:
            config = json.loads(config_path.read_text(encoding="utf-8-sig"))
            venv = self.runtime_root / ".venv-neural"
            values = dict(line.split(" = ", 1) for line in
                          (venv / "pyvenv.cfg").read_text(encoding="utf-8").splitlines() if " = " in line)
            executable = Path(values["executable"])
            packages = venv / "Lib/site-packages" if os.name == "nt" else next((venv / "lib").glob("python*/site-packages"))
            ready = executable.is_file() and (packages / "sentence_transformers").is_dir()
            revision = str(config.get("encoder_revision", ""))
            ready = ready and config.get("encoder_model") == "BAAI/bge-m3" and bool(re.fullmatch(r"[a-f0-9]{40}", revision))
            return {"available": bool(ready), "model": "BAAI/bge-m3", "revision": revision,
                    "device": "cpu", "batch_size": 2, "threads": 2,
                    "max_length": max(128, min(512, int(config.get("max_length", 256)))),
                    "executable": str(executable), "packages": str(packages)}
        except (OSError, ValueError, KeyError, StopIteration):
            return {"available": False, "model": "BAAI/bge-m3"}

    def command(self, directory, runtime):
        # Spawn the actual base interpreter, not a Windows venv launcher with an untracked child.
        return [runtime["executable"], "-B", "-u", "-X", "utf8", "-m", "src.semantic_worker",
                "--job-dir", str(directory), "--parent-pid", str(os.getpid()),
                "--site-packages", runtime["packages"]]

    def _active(self):
        return next((j for j in self.jobs.values() if j["status"] not in TERMINAL), None)

    def info(self, workspace_id):
        with self.lock:
            active = self._active()
            runtime = self.runtime()
            return {"available": runtime["available"], "model": runtime["model"],
                    "busy": active is not None,
                    "active_job": self._public(active) if active and active["workspace_id"] == workspace_id else None}

    def assert_idle(self, workspace_id):
        with self.lock:
            active = self._active()
            if active and active["workspace_id"] == workspace_id:
                raise ValueError("BGE-M3 đang rà soát kho này. Hãy chờ hoặc dừng lượt chạy trước khi sửa tài liệu, nhãn hay lưu trữ kho.")

    def start(self, folder, groups, template, bm25_config):
        with self.lock:
            if self._active():
                raise ValueError("Đang có một lượt BGE-M3 chạy. Hãy chờ hoặc dừng lượt đó trước.")
            finished = [key for key, value in self.jobs.items() if value["status"] in TERMINAL]
            for old in finished[:-20]:
                del self.jobs[old]
            runtime = self.runtime()
            if not runtime["available"]:
                raise ValueError("Chưa có môi trường BGE-M3. Cài requirements-neural.txt trong .venv-neural và cấu hình model trước.")
            job_id = uuid.uuid4().hex
            directory = self.root / "data/neural_jobs" / job_id
            snapshot = directory / "snapshot"
            snapshot.mkdir(parents=True)
            initial = fingerprint(folder)
            for name in INPUT_FILES:
                source = folder / name
                if source.exists():
                    (snapshot / name).write_bytes(source.read_bytes())
            # Only pass already-validated queries. No mutable UI state is consulted later.
            queries = [{k: deepcopy(g[k]) for k in ("query", "query_type", "change")} for g in groups]
            template = deepcopy(template)
            request = {"queries": queries, "top_k": template.pop("_top_k"), "runtime": runtime,
                       "bm25_config": bm25_config, "input_hashes": initial,
                       "cache_dir": str(self.runtime_root / "data/neural_cache")}
            write_json(directory / "request.json", request)
            write_json(directory / "progress.json", {"stage": "starting", "done": 0, "total": len(queries)})
            env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                       HF_HUB_DISABLE_PROGRESS_BARS="1", TOKENIZERS_PARALLELISM="false",
                       OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
            with (directory / "worker.log").open("wb") as log:
                process = subprocess.Popen(self.command(directory, runtime), cwd=self.runtime_root,
                                           env=env, stdout=log, stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            job = {"job_id": job_id, "workspace_id": template["workspace_id"], "status": "running",
                   "created_at": datetime.now(timezone.utc).isoformat(),
                   "directory": directory, "process": process, "folder": Path(folder),
                   "hashes": initial, "template": deepcopy(template)}
            self.jobs[job_id] = job
            threading.Thread(target=self._watch, args=(job,), daemon=True,
                             name="semantic-" + job_id[:8]).start()
            return self._public(job)

    def _public(self, job):
        value = {key: job[key] for key in ("job_id", "workspace_id", "status", "created_at")}
        try:
            value["progress"] = json.loads((job["directory"] / "progress.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            value["progress"] = {"stage": "starting"}
        for key in ("error", "run"):
            if key in job:
                value[key] = job[key]
        return value

    def status(self, job_id, workspace_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job or job["workspace_id"] != workspace_id:
                return None
            return self._public(job)

    @staticmethod
    def _stop(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)

    def cancel(self, job_id, workspace_id):
        # API already holds guard; watcher acquires guard before lock as well.
        with self.guard, self.lock:
            job = self.jobs.get(job_id)
            if not job or job["workspace_id"] != workspace_id:
                return None
            if job["status"] not in TERMINAL:
                self._stop(job["process"])
                job.update(status="cancelled", error="Đã dừng BGE-M3 và kết thúc tiến trình. Không lưu báo cáo dở.")
            return self._public(job)

    def _watch(self, job):
        timed_out = False
        try:
            job["process"].wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            self._stop(job["process"])
        with self.guard, self.lock:
            if job["status"] in TERMINAL:
                return
            try:
                if timed_out:
                    raise ValueError("BGE-M3 vượt thời gian tối đa; tiến trình đã dừng để trả RAM.")
                if job["process"].returncode != 0:
                    error_file = job["directory"] / "error.json"
                    message = json.loads(error_file.read_text(encoding="utf-8"))["error"] if error_file.exists() else "Không khởi chạy được mô hình; kiểm tra môi trường neural và trọng số BGE-M3 đã tải."
                    raise ValueError(message)
                if fingerprint(job["folder"]) != job["hashes"]:
                    raise ValueError("Kho tài liệu hoặc nhãn đã thay đổi trong khi chạy. Kết quả cũ không được lưu; hãy rà soát lại.")
                result = json.loads((job["directory"] / "output.json").read_text(encoding="utf-8"))
                run = {**job["template"], "groups": result["groups"], "method": METHOD,
                       "runtime": result["runtime"], "input_hashes": job["hashes"],
                       "completed_at": datetime.now(timezone.utc).isoformat()}
                self.store.save_review(run)
                job.update(status="completed", run=run)
            except Exception as error:
                job.update(status="failed", error=str(error))

    def close(self):
        with self.guard, self.lock:
            for job in self.jobs.values():
                if job["status"] not in TERMINAL:
                    self._stop(job["process"])
                    job.update(status="cancelled", error="Máy chủ đã dừng lượt BGE-M3.")
