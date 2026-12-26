"""Indexed BM25, dense retrieval, RRF and optional cross-encoder reranking."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
import importlib.metadata


LEGAL_ABBREVIATIONS: dict[str, tuple[str, ...]] = {
    "hđlđ": ("hợp", "đồng", "lao", "động"),
    "hdld": ("hợp", "đồng", "lao", "động"),
    "nsdlđ": ("người", "sử", "dụng", "lao", "động"),
    "nsdld": ("người", "sử", "dụng", "lao", "động"),
    "nlđ": ("người", "lao", "động"),
    "nld": ("người", "lao", "động"),
    "bhxh": ("bảo", "hiểm", "xã", "hội"),
    "bhtn": ("bảo", "hiểm", "thất", "nghiệp"),
    "bhyt": ("bảo", "hiểm", "y", "tế"),
    "bllđ": ("bộ", "luật", "lao", "động"),
    "blld": ("bộ", "luật", "lao", "động"),
    "atvslđ": ("an", "toàn", "vệ", "sinh", "lao", "động"),
    "atvsld": ("an", "toàn", "vệ", "sinh", "lao", "động"),
    "shtt": ("sở", "hữu", "trí", "tuệ"),
    "tncn": ("thu", "nhập", "cá", "nhân"),
    "ubnd": ("ủy", "ban", "nhân", "dân"),
    "gdnn": ("giáo", "dục", "nghề", "nghiệp"),
    "econtract": ("hợp", "đồng", "điện", "tử"),
    "ot": ("làm", "thêm", "giờ"),
    "gtgt": ("giá", "trị", "gia", "tăng"),
    "hđđt": ("hóa", "đơn", "điện", "tử"),
    "hddt": ("hóa", "đơn", "điện", "tử"),
    "đhđcđ": ("đại", "hội", "đồng", "cổ", "đông"),
    "dhdcd": ("đại", "hội", "đồng", "cổ", "đông"),
    "hđqt": ("hội", "đồng", "quản", "trị"),
    "hdqt": ("hội", "đồng", "quản", "trị"),
    "hđtv": ("hội", "đồng", "thành", "viên"),
    "hdtv": ("hội", "đồng", "thành", "viên"),
    "attt": ("an", "toàn", "thông", "tin"),
    "dpia": ("đánh", "giá", "tác", "động", "dữ", "liệu"),
    "ntd": ("người", "tiêu", "dùng"),
    "tmđt": ("thương", "mại", "điện", "tử"),
    "tmdt": ("thương", "mại", "điện", "tử"),
    "nda": ("thỏa", "thuận", "bảo", "mật", "bí", "mật", "kinh", "doanh"),
    "pccc": ("phòng", "cháy", "chữa", "cháy"),
    "cnch": ("cứu", "nạn", "cứu", "hộ"),
    "bvmt": ("bảo", "vệ", "môi", "trường"),
    "ctnh": ("chất", "thải", "nguy", "hại"),
    "pctn": ("phòng", "chống", "tham", "nhũng"),
    "hđtm": ("hợp", "đồng", "thương", "mại"),
    "hdtm": ("hợp", "đồng", "thương", "mại"),
    "blds": ("bộ", "luật", "dân", "sự"),
    "tndn": ("thu", "nhập", "doanh", "nghiệp"),
    "ebitda": ("chi", "phí", "lãi", "vay", "giao", "dịch", "liên", "kết"),
    "hsmt": ("hồ", "sơ", "mời", "thầu"),
    "fdi": ("vốn", "đầu", "tư", "nước", "ngoài"),
}


def tokenize(text: str) -> list[str]:
    # Baseline uses Vietnamese syllables, preserving diacritics and numbers.
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold(), flags=re.UNICODE)


def expand_legal_tokens(tokens: list[str]) -> list[str]:
    """Append canonical Vietnamese legal terms for common HR abbreviations."""
    expanded = list(tokens)
    for token in tokens:
        extra = LEGAL_ABBREVIATIONS.get(token)
        if extra:
            expanded.extend(extra)
    return expanded


class BM25Index:
    def __init__(self, documents: list[dict], k1: float = 1.2, b: float = 0.75):
        self.documents = documents
        self.k1, self.b = k1, b
        self.tokens = [expand_legal_tokens(tokenize(doc["text"])) for doc in documents]
        self.frequencies = [Counter(tokens) for tokens in self.tokens]
        self.average_length = sum(map(len, self.tokens)) / len(documents) if documents else 1
        self.average_length = self.average_length or 1
        df = Counter(term for tokens in self.tokens for term in set(tokens))
        self.idf = {term: math.log(1 + (len(documents) - n + 0.5) / (n + 0.5))
                    for term, n in df.items()}

    def score(self, query: str) -> list[tuple[str, float]]:
        query_terms = set(expand_legal_tokens(tokenize(query)))
        scores = []
        for doc, tokens, tf in zip(self.documents, self.tokens, self.frequencies):
            norm = self.k1 * (1 - self.b + self.b * len(tokens) / self.average_length)
            score = sum(self.idf.get(term, 0) * tf[term] * (self.k1 + 1) / (tf[term] + norm)
                        for term in query_terms if tf[term])
            scores.append((doc["id"], score))
        return sorted(scores, key=lambda item: (-item[1], item[0]))

    def rank(self, query: str) -> list[str]:
        # Zero-score documents remain in a complete ranking, with ID tie-breaking.
        return [key for key, _ in self.score(query)]


def bm25(query: str, documents: list[dict]) -> list[str]:
    return BM25Index(documents).rank(query)


LEGAL_SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    ("quốc khánh", "mùng 2 tháng 9", "ngày 2/9", "02/9", "lễ tháng chín", "đầu tháng chín"),
    ("đơn phương chấm dứt", "xin nghỉ việc", "nghỉ ngang", "thôi việc trước hạn", "tự ý nghỉ"),
    ("tự ý bỏ việc", "nghỉ ngang không phép", "bỏ việc liên tục", "vắng mặt không lý do"),
    ("làm thêm giờ", "tăng ca", "ngoài giờ", "overtime", "ot"),
    ("bảng kê trả lương", "phiếu lương", "payslip", "chi tiết lương"),
    ("hợp đồng điện tử", "ký số hợp đồng", "econtract", "hợp đồng lao động điện tử"),
    ("thanh toán không dùng tiền mặt", "chuyển khoản", "không trả tiền mặt", "chi tiền mặt"),
    ("hóa đơn điện tử", "hóa đơn đỏ", "hóa đơn gtgt", "chứng từ bán hàng", "máy tính tiền"),
    ("dữ liệu cá nhân", "hồ sơ nhân sự", "hồ sơ ứng viên", "thông tin khách hàng", "quyền riêng tư"),
    ("dữ liệu cá nhân nhạy cảm", "sinh trắc học", "vân tay", "khuôn mặt", "hồ sơ sức khỏe"),
    ("đánh giá tác động", "dpia", "chuyển dữ liệu ra nước ngoài", "máy chủ nước ngoài", "đám mây khu vực"),
    ("vi phạm dữ liệu", "lộ lọt dữ liệu", "rò rỉ thông tin", "xâm nhập hệ thống", "thất thoát dữ liệu"),
    ("người đại diện theo pháp luật", "tổng giám đốc ký", "con dấu tròn", "thông báo mẫu dấu", "dấu ướt"),
    ("giao dịch bên liên quan", "người thân quản lý", "công ty của cổ đông", "xung đột lợi ích"),
    ("chủ sở hữu hưởng lợi", "beneficial owner", "cổ đông chi phối", "sở hữu gián tiếp 25%"),
    ("hợp đồng theo mẫu", "điều khoản chuẩn", "điều kiện giao dịch chung", "điều khoản in sẵn"),
    ("khuyến mại", "giảm giá sâu", "xả kho", "chiết khấu", "tặng quà", "phiếu giảm giá"),
    ("quyền tác giả", "mã nguồn", "phần mềm nội bộ", "thuật toán", "sản phẩm sáng tạo"),
    ("bí mật kinh doanh", "thỏa thuận bảo mật", "nda", "thông tin mật"),
    ("phạt vi phạm hợp đồng", "chế tài vi phạm", "phạt chậm tiến độ", "trần 8%"),
    ("phòng cháy chữa cháy", "bình cứu hỏa", "chuông báo cháy", "lối thoát hiểm", "lối thoát nạn", "sạc xe điện"),
    ("phân loại chất thải", "rác thải sản xuất", "gom chung rác", "chất thải nguy hại", "dầu thải", "pin ắc quy"),
    ("đấu thầu qua mạng", "hồ sơ mời thầu", "chào thầu", "chỉ định nhà thầu", "mạng đấu thầu quốc gia"),
    ("bảo lãnh thực hiện hợp đồng", "tiền ký quỹ", "tiền đặt cọc gói thầu", "bảo lãnh ngân hàng"),
    ("trí tuệ nhân tạo", "hệ thống ai", "nội dung tạo bởi ai", "gắn nhãn ai"),
    ("tài sản số", "tài sản mã hóa", "tài sản ảo"),
)


def _norm_plain(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").casefold())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return " ".join(s.replace("đ", "d").split())


def contextual_document_text(doc: dict) -> str:
    """Build Contextual Retrieval representation prepending document title & section header."""
    title = str(doc.get("title") or doc.get("document_id") or "").strip()
    section = str(doc.get("section") or "").strip()
    text = str(doc.get("text") or "").strip()
    header = " · ".join(p for p in (title, section) if p and p != "Nội dung")
    return f"[{header}] {text}" if header else text


def contextual_rerank(query: str, documents: list[dict], scored: list[tuple[str, float]],
                      top_n: int = 25) -> list[tuple[str, float]]:
    """Lightweight stage-2 reranker boosting exact bigrams, section titles, and legal-colloquial synonyms."""
    if not scored:
        return scored
    q_tokens = expand_legal_tokens(tokenize(query))
    q_set = set(q_tokens)
    q_bigrams = {f"{a} {b}" for a, b in zip(q_tokens, q_tokens[1:]) if len(a) > 1 and len(b) > 1}
    q_norm = _norm_plain(query)
    active_syn_groups = [
        [_norm_plain(phrase) for phrase in group]
        for group in LEGAL_SYNONYM_GROUPS
        if any(_norm_plain(phrase) in q_norm for phrase in group)
    ]
    by_id = {doc["id"]: doc for doc in documents}
    head = scored[:top_n]
    tail = scored[top_n:]
    reranked = []
    for doc_id, base_score in head:
        doc = by_id.get(doc_id, {})
        d_text = doc.get("text", "")
        d_norm = _norm_plain(d_text + " " + doc.get("section", ""))
        syn_hits = sum(1 for group in active_syn_groups if any(p in d_norm for p in group))
        if base_score <= 0 and syn_hits == 0:
            reranked.append((doc_id, base_score))
            continue
        effective_base = base_score if base_score > 0 else 0.35
        d_tokens = expand_legal_tokens(tokenize(d_text))
        d_bigrams = {f"{a} {b}" for a, b in zip(d_tokens, d_tokens[1:])}
        sec_tokens = set(expand_legal_tokens(tokenize(doc.get("section", "") + " " + doc.get("title", ""))))
        bigram_hits = len(q_bigrams & d_bigrams)
        sec_hits = len(q_set & sec_tokens)
        boost = (
            1.0
            + min(0.35, 0.06 * bigram_hits)
            + min(0.20, 0.04 * sec_hits)
            + min(0.45, 0.22 * syn_hits)
        )
        reranked.append((doc_id, round(effective_base * boost, 6)))
    reranked.sort(key=lambda item: (-item[1], item[0]))
    return reranked + tail


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    if k < 0:
        raise ValueError("RRF k phải >= 0")
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen = set()
        for doc_id in ranking:
            if doc_id in seen:
                continue
            seen.add(doc_id)
            scores[doc_id] = scores.get(doc_id, 0.0) + 1 / (k + len(seen))
    return sorted(scores, key=lambda doc_id: (-scores[doc_id], doc_id))


class NeuralRetriever:
    def __init__(self, documents: list[dict], *, load_reranker: bool = True,
                 encoder_model: str = "BAAI/bge-m3",
                 reranker_model: str = "BAAI/bge-reranker-v2-m3",
                 encoder_revision: str | None = None, reranker_revision: str | None = None,
                 device: str | None = None, batch_size: int = 8, max_length: int = 512,
                 cache_dir: Path | None = None, threads: int | None = None,
                 bm25_k1: float = 1.2, bm25_b: float = 0.75,
                 local_files_only: bool = False, contextual: bool = False, progress=None):
        if not documents:
            raise ValueError("Kho đoạn tài liệu rỗng")
        try:
            import numpy as np
            from sentence_transformers import CrossEncoder, SentenceTransformer
        except ImportError as error:
            raise RuntimeError("Cài requirements-neural.txt trước khi chạy phương pháp neural") from error
        if batch_size < 1 or max_length < 1 or (threads is not None and threads < 1):
            raise ValueError("batch_size, max_length and threads must be positive")
        if len({d["id"] for d in documents}) != len(documents):
            raise ValueError("Duplicate document IDs")
        import torch
        if threads is not None:
            torch.set_num_threads(threads)
        from .embedding_cache import document_vectors
        self.np = np
        self.documents = documents
        self.by_id = {doc["id"]: doc for doc in documents}
        self.bm25 = BM25Index(documents, k1=bm25_k1, b=bm25_b)
        self.batch_size = batch_size
        self.encoder = SentenceTransformer(encoder_model, device=device, revision=encoder_revision,
                                           trust_remote_code=False, local_files_only=local_files_only)
        self.encoder.max_seq_length = max_length
        config = getattr(getattr(self.encoder[0], "auto_model", None), "config", None)
        resolved_revision = getattr(config, "_commit_hash", None) or encoder_revision
        pinned = bool(resolved_revision and re.fullmatch(r"[0-9a-f]{40,64}", resolved_revision))
        identity = {"model": encoder_model, "revision": resolved_revision,
                    "max_length": max_length, "normalize": True,
                    "versions": {name: importlib.metadata.version(name) for name in
                                 ("sentence-transformers", "transformers", "torch", "numpy")}}
        if contextual:
            identity["contextual"] = True
        self.vectors, self.cache_info = document_vectors(
            self.encoder, documents, identity=identity, batch_size=batch_size,
            cache_dir=Path(cache_dir) if cache_dir is not None and pinned else None,
            contextual=contextual, progress=progress)
        if cache_dir is not None and not pinned:
            self.cache_info["disabled_reason"] = "Encoder revision is not an immutable commit"
        self.runtime_info = {"encoder": identity, "device": str(self.encoder.device),
                             "threads": torch.get_num_threads(),
                             "document_cache": self.cache_info,
                             "bm25_k1": bm25_k1, "bm25_b": bm25_b}
        self.reranker = (CrossEncoder(reranker_model, device=device, max_length=max_length,
                                     revision=reranker_revision) if load_reranker else None)

    def rank_dense(self, query: str) -> list[str]:
        vector = self.encoder.encode(query, normalize_embeddings=True, show_progress_bar=False)
        scores = self.vectors @ vector
        return [self.documents[i]["id"] for i in sorted(
            range(len(self.documents)), key=lambda i: (-float(scores[i]), self.documents[i]["id"]))]

    def score_hybrid(self, query: str, *, vector=None, candidate_count=50):
        """RRF combines positive lexical matches and semantic candidates, retaining evidence."""
        if candidate_count < 1:
            raise ValueError("candidate_count must be positive")
        if vector is None:
            vector = self.encoder.encode(query, normalize_embeddings=True,
                                         show_progress_bar=False, convert_to_numpy=True)
        dense_scores = self.vectors @ vector
        dense_order = sorted(range(len(self.documents)),
                             key=lambda i: (-float(dense_scores[i]), self.documents[i]["id"]))
        lexical = self.bm25.score(query)
        lexical_scores = dict(lexical)
        dense_by_id = {self.documents[i]["id"]: float(dense_scores[i]) for i in dense_order}
        rankings = [[key for key, score in lexical if score > 0][:candidate_count],
                    [self.documents[i]["id"] for i in dense_order[:candidate_count]]]
        scores = {}
        for ranking in rankings:
            for rank, key in enumerate(ranking, 1):
                scores[key] = scores.get(key, 0.0) + 1 / (60 + rank)
        ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        evidence = {key: {"bm25_score": round(lexical_scores[key], 6),
                          "dense_score": round(dense_by_id[key], 6)} for key in scores}
        return ordered, evidence

    def rank_hybrid(self, query: str) -> list[str]:
        return reciprocal_rank_fusion([self.bm25.rank(query), self.rank_dense(query)])

    def rank_hybrid_contextual(self, query: str, top_n: int = 25) -> list[str]:
        """Stage-2 Contextual + Synonym Reranker applied on top of Hybrid RRF (BM25 + BGE-M3)."""
        ordered, _ = self.score_hybrid(query, candidate_count=max(50, top_n))
        reranked = contextual_rerank(query, self.documents, ordered, top_n=top_n)
        seen = {doc_id for doc_id, _ in reranked}
        tail = [d["id"] for d in self.documents if d["id"] not in seen]
        return [doc_id for doc_id, _ in reranked] + tail

    def rank(self, query: str, candidate_count: int = 10) -> list[str]:
        if candidate_count < 1:
            raise ValueError("candidate_count phải > 0")
        if self.reranker is None:
            raise RuntimeError("Reranker chưa được nạp")
        fused = self.rank_hybrid(query)
        candidates = fused[:candidate_count]
        scores = self.reranker.predict(
            [(query, self.by_id[key]["text"]) for key in candidates],
            batch_size=self.batch_size, show_progress_bar=False,
        )
        head = [key for key, _ in sorted(zip(candidates, scores),
                                        key=lambda item: (-float(item[1]), item[0]))]
        # Keep the unre-ranked tail so Recall@k remains defined for k > candidate_count.
        return head + fused[candidate_count:]
