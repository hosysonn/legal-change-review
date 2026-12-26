"""Content-addressed document vectors; no query cache or pickle deserialization."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path


def _doc_text(doc: dict, contextual: bool) -> str:
    if not contextual:
        return doc["text"]
    title = str(doc.get("title") or doc.get("document_id") or "").strip()
    section = str(doc.get("section") or "").strip()
    header = " · ".join(p for p in (title, section) if p and p != "Nội dung")
    return f"[{header}] {doc['text']}" if header else doc["text"]


def document_vectors(encoder, documents, *, identity: dict, batch_size: int,
                     cache_dir: Path | None = None, contextual: bool = False, progress=None):
    import numpy as np

    encoded_texts = [_doc_text(d, contextual) for d in documents]
    manifest = {"schema": 1, "encoder": identity,
                "documents": [{"id": d["id"], "text": t} for d, t in zip(documents, encoded_texts)]}
    serialized = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    key = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    dimension = encoder.get_sentence_embedding_dimension()
    info = {"key": key, "hit": False, "enabled": cache_dir is not None,
            "documents": len(documents), "dimension": dimension}
    path = Path(cache_dir) / f"{key}.npz" if cache_dir is not None else None

    def valid(vectors):
        return (vectors.shape == (len(documents), dimension) and
                vectors.dtype == np.float32 and np.isfinite(vectors).all() and
                np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=0.005))

    if path is not None:
        info["path"] = str(path)
        if path.exists():
            try:
                with np.load(path, allow_pickle=False) as stored:
                    vectors = stored["vectors"]
                    if stored["key"].item() == key and valid(vectors):
                        if progress:
                            progress(len(documents), len(documents))
                        return vectors, dict(info, hit=True)
                info["rebuild_reason"] = "invalid_payload"
            except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile):
                info["rebuild_reason"] = "unreadable_cache"
    if progress:
        batches = []
        progress(0, len(documents))
        for start in range(0, len(documents), batch_size):
            texts = encoded_texts[start:start + batch_size]
            batches.append(np.asarray(encoder.encode(
                texts, normalize_embeddings=True, show_progress_bar=False,
                batch_size=batch_size, convert_to_numpy=True), dtype=np.float32))
            progress(min(start + batch_size, len(documents)), len(documents))
        vectors = np.concatenate(batches, axis=0)
    else:
        vectors = np.asarray(encoder.encode(
            encoded_texts, normalize_embeddings=True,
            show_progress_bar=False, batch_size=batch_size, convert_to_numpy=True,
        ), dtype=np.float32)
    if not valid(vectors):
        raise ValueError("Encoder returned invalid or unnormalized document vectors")
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                np.savez_compressed(stream, key=np.array(key), vectors=vectors)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return vectors, info
