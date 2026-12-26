import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
import unicodedata
from pathlib import Path
from src.cli import write_report
from src.data import load_dataset, read_jsonl, validate
from src.evaluation import metrics_at_k, ndcg_at_k
from src.retrieval import BM25Index, NeuralRetriever, reciprocal_rank_fusion, tokenize

ROOT = Path(__file__).resolve().parents[1]


class MetricTests(unittest.TestCase):
    def test_hand_calculated_metrics(self):
        m = metrics_at_k(["x", "a", "b"], {"a", "b", "c"}, 3)
        self.assertAlmostEqual(m["Recall@3"], 2 / 3)
        self.assertEqual(m["MRR@3"], 0.5)
        self.assertAlmostEqual(m["nDCG@3"], (1/math.log2(3)+0.5)/(1+1/math.log2(3)+0.5))

    def test_empty_labels_undefined(self):
        self.assertTrue(all(v is None for v in metrics_at_k(["a"], set(), 3).values()))

    def test_perfect_and_missing(self):
        self.assertEqual(ndcg_at_k(["a", "b"], {"a", "b"}, 9), 1)
        self.assertEqual(ndcg_at_k(["x"], {"a"}, 3), 0)

    def test_invalid_rankings_and_cutoff(self):
        for ranking, k in [(["a", "a"], 3), (["a"], 0)]:
            with self.assertRaises(ValueError):
                metrics_at_k(ranking, {"a"}, k)


class RetrievalTests(unittest.TestCase):
    def test_unicode_and_numbers(self):
        text = "nghỉ Quốc khánh 02/09"
        self.assertEqual(tokenize(text), tokenize(unicodedata.normalize("NFD", text)))
        self.assertIn("02", tokenize(text))

    def test_bm25_and_zero_ties(self):
        idx = BM25Index([{"id":"z","text":"nghỉ lễ"},{"id":"a","text":"hồ sơ"}])
        self.assertEqual(idx.rank("nghỉ"), ["z", "a"])
        self.assertEqual(idx.rank("xyz"), ["a", "z"])
        self.assertEqual(BM25Index([]).rank("nghỉ"), [])

    def test_rrf_consensus_and_duplicates(self):
        self.assertEqual(reciprocal_rank_fusion([["a","b"],["b","c"]])[0], "b")
        self.assertEqual(reciprocal_rank_fusion([["a","a","b"]]),
                         reciprocal_rank_fusion([["a","b"]]))

    def test_reranker_keeps_tail_without_models(self):
        retriever = NeuralRetriever.__new__(NeuralRetriever)
        retriever.batch_size = 2
        retriever.by_id = {key: {"text":key} for key in ["a","b","c"]}
        retriever.rank_hybrid = lambda query: ["a","b","c"]
        class FakeReranker:
            def predict(self, pairs, **kwargs):
                return [0.1, 0.9]
        retriever.reranker = FakeReranker()
        self.assertEqual(retriever.rank("q", 2), ["b","a","c"])

    def test_legal_abbreviation_expansion(self):
        docs = [
            {"id": "d1", "text": "NLĐ làm việc theo HĐLĐ được tham gia BHXH bắt buộc."},
            {"id": "d2", "text": "Quy định trang phục văn phòng và thẻ nhân viên."},
        ]
        index = BM25Index(docs)
        scores = dict(index.score("bảo hiểm xã hội cho người lao động"))
        self.assertGreater(scores["d1"], 0)
        self.assertEqual(scores["d2"], 0)
        self.assertEqual(index.rank("hợp đồng lao động")[0], "d1")

    def test_diff_analyzer_and_article_split(self):
        from src.diff_analyzer import analyze_passage_diff
        from src.ingest import passages_for
        change = {
            "id": "VN-HR-001", "display_name": "Nghỉ lễ Quốc khánh",
            "new_locator": "Điều 112 khoản 1 điểm đ",
            "old_text": "Ngày Quốc khánh 01 ngày (02/9).",
            "new_text": "Quốc khánh: 02 ngày (02/9 và 01 ngày liền kề).",
            "change_query": "Nghỉ Quốc khánh tăng từ 01 ngày lên 02 ngày.",
        }
        passage = {"id": "P1", "title": "Nội quy", "section": "Nghỉ lễ",
                   "text": "Điều 9. NLĐ được nghỉ Quốc khánh 01 ngày (ngày 02/9)."}
        diff = analyze_passage_diff(change, passage)
        self.assertEqual(diff["severity"], "high")
        self.assertTrue(diff["mismatches"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "policy.txt"
            p.write_text("CHƯƠNG I. QUY ĐỊNH\n\nĐiều 1. Nội dung một.\n\nĐiều 2. Nội dung hai.", encoding="utf-8")
            chunks = passages_for(p, Path(tmp), 1200)
            self.assertEqual(len(chunks), 2)
            self.assertEqual(chunks[0]["section"], "CHƯƠNG I. QUY ĐỊNH")


class DataTests(unittest.TestCase):
    def setUp(self):
        self.changes, self.documents, self.qrels = load_dataset(ROOT/"data/pilot_hr", True)

    def test_annotations_cover_corpus(self):
        labels = read_jsonl(ROOT/"data/pilot_hr/annotations.jsonl")
        pairs = {(x["change_id"],x["document_id"]) for x in labels}
        self.assertEqual(pairs, {(c["id"],d["id"]) for c in self.changes for d in self.documents})
        self.assertEqual(len(labels), len(pairs))
        for c in self.changes:
            self.assertEqual(set(self.qrels[c["id"]]), {
                x["document_id"] for x in labels if x["change_id"]==c["id"] and x["relevant"]})

    def test_bad_synthetic_type(self):
        self.changes[0]["synthetic"] = "false"
        with self.assertRaisesRegex(ValueError, "synthetic"):
            validate(self.changes, self.documents, self.qrels)

    def test_real_sources_and_dates_required(self):
        for field,value in [("effective_date","2021-02-30"),("old_source_url",""),("new_locator","")]:
            rows = copy.deepcopy(self.changes)
            rows[0][field] = value
            with self.assertRaises(ValueError):
                validate(rows, self.documents, self.qrels)

    def test_bad_qrels(self):
        for value in ["HR01", ["missing"], ["HR01","HR01"]]:
            with self.assertRaises(ValueError):
                validate(self.changes, self.documents, {"VN-HR-001":value})

    def test_split_leakage(self):
        other = dict(self.changes[0], id="second", split="test")
        with self.assertRaisesRegex(ValueError, "nhiều split"):
            validate(self.changes+[other], self.documents)

    def test_bom_and_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"changes.jsonl"
            path.write_text('\ufeff{"id":"x"}\n', encoding="utf-8")
            self.assertEqual(read_jsonl(path), [{"id":"x"}])
            path.write_text('{}\nnot-json', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, ":2:"):
                read_jsonl(path)


class IntegrationTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable,"-B","-X","utf8","-m","src.cli",*args],
                              cwd=ROOT,text=True,encoding="utf-8",capture_output=True)

    def test_original_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.cli("--mode","evaluate","--output",tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads((Path(tmp)/"results.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(report["summary"][0]["MRR@3"], 5/6)
            self.assertEqual(report["summary"][1]["MRR@3"], 1)
            self.assertEqual(len(report["runs"]), 6)

    def test_pilot_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.cli("--mode","evaluate","--data","data/pilot_hr","--k","5",
                              "--split","pilot","--output",tmp)
            self.assertEqual(result.returncode,0,result.stderr)
            report = json.loads((Path(tmp)/"results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(report["runs"]),2)
            self.assertEqual(len(report["runs"][0]["hits"]),5)
            self.assertEqual(len(report["reproducibility"]["input_sha256"]),3)
            for name in ["results.json","summary.csv","review.html"]:
                self.assertTrue((Path(tmp)/name).exists())

    def test_no_labels_compare_and_empty_labels_evaluation(self):
        changes,docs,_ = load_dataset(ROOT/"data")
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name,rows in [("changes",changes),("documents",docs)]:
                (folder/f"{name}.jsonl").write_text(
                    "\n".join(json.dumps(row) for row in rows),encoding="utf-8")
            self.assertEqual(self.cli("--data",tmp).returncode,0)
            self.assertEqual(self.cli("--mode","evaluate","--data",tmp).returncode,2)
            (folder/"qrels.json").write_text(json.dumps({c["id"]:[] for c in changes}),encoding="utf-8")
            result=self.cli("--mode","evaluate","--data",tmp,"--output",str(folder/"out"))
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads((folder/"out/results.json").read_text(encoding="utf-8"))
            self.assertIsNone(report["summary"][0]["Recall@3"])
            self.assertEqual(report["summary"][0]["no_relevant_queries"],3)

    def test_null_qrels_rejected(self):
        changes,docs,_ = load_dataset(ROOT/"data")
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name,rows in [("changes",changes),("documents",docs)]:
                (folder/f"{name}.jsonl").write_text(
                    "\n".join(json.dumps(row) for row in rows),encoding="utf-8")
            (folder/"qrels.json").write_text("null",encoding="utf-8")
            result=self.cli("--mode","evaluate","--data",tmp)
            self.assertEqual(result.returncode,2)
            self.assertIn("qrels.json",result.stderr)

    def test_invalid_k_and_empty_split(self):
        self.assertEqual(self.cli("--k","0").returncode,2)
        self.assertEqual(self.cli("--data","data/pilot_hr","--split","test").returncode,2)

    def test_html_escapes(self):
        c={"id":"<script>x</script>","old_text":"<img src=x>","new_text":"n",
           "change_query":"q","source_url":"javascript:alert(1)"}
        report={"summary":[],"dataset_note":"<script>bad</script>","mode":"compare","split":"all",
                "change_count":1,"document_count":1,"changes":[c],"runs":[]}
        with tempfile.TemporaryDirectory() as tmp:
            write_report(Path(tmp),report)
            content=(Path(tmp)/"review.html").read_text(encoding="utf-8")
            self.assertNotIn("<script>",content)
            self.assertNotIn('href="javascript:',content)
            self.assertIn("&lt;img",content)

    def test_docx_table_headers_overlap_synonyms_and_obligation_conflicts(self):
        from src.diff_analyzer import analyze_passage_diff
        from src.ingest import passages_for, split_long
        from src.retrieval import BM25Index, contextual_rerank

        # 1. Header-aware DOCX table extraction on our v1 demo doc
        v1 = ROOT / "sample_test_docs/demo_version_diff/Noi_quy_Cong_ty_ABC_v1_2020.docx"
        if v1.exists():
            docs = passages_for(v1, v1.parent, 1200)
            joined = "\n".join(d["text"] for d in docs)
            self.assertIn("[Bảng] Chế độ áp dụng: Nghỉ lễ Quốc khánh", joined)

        # 2. Sliding-window overlap preserves parent "Điều X." heading
        long_art = "Điều 9. Nghỉ lễ: " + ("Nội dung quy định chế độ nghỉ hưởng nguyên lương. " * 35)
        chunks = split_long(long_art, 400, overlap=120)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(chunks[1].startswith("Điều 9. Nghỉ lễ: (tiếp)"))

        # 3. Legal-colloquial synonym reranking catches indirect wording ("tháng Chín" -> "Quốc khánh")
        mini_docs = [
            {"id": "A", "title": "Nội quy", "section": "Chấm công", "text": "Chấm công kỳ lễ đầu tháng Chín tính một ngày nghỉ."},
            {"id": "B", "title": "Nội quy", "section": "Nghỉ lễ", "text": "Nghỉ hưởng nguyên lương dịp Tết Dương lịch 01 ngày."},
        ]
        idx = BM25Index(mini_docs)
        reranked = contextual_rerank("Thời lượng nghỉ lễ Quốc khánh tăng lên 02 ngày", mini_docs, idx.score("Quốc khánh"))
        self.assertEqual(reranked[0][0], "A")

        # 4. Obligation / negation conflict detection
        change = {
            "id": "VN-DATA-001",
            "display_name": "DPIA & chuyển dữ liệu ra nước ngoài",
            "new_locator": "Luật BVDLCN 91/2025/QH15",
            "old_text": "Nghị định 13/2023 yêu cầu lập hồ sơ DPIA.",
            "new_text": "Từ 01/01/2026, Luật 91/2025/QH15 bắt buộc doanh nghiệp phải lập hồ sơ đánh giá tác động (DPIA) khi chuyển dữ liệu ra nước ngoài.",
            "change_query": "Bắt buộc lập hồ sơ DPIA khi chuyển dữ liệu cá nhân ra nước ngoài.",
        }
        passage = {
            "id": "P1", "section": "CHƯƠNG II",
            "text": "Hồ sơ nhân sự được sao lưu sang máy chủ nước ngoài mà không cần lập DPIA và nhân viên mặc định đồng ý.",
        }
        diff = analyze_passage_diff(change, passage)
        self.assertEqual(diff["severity"], "high")
        self.assertTrue(diff["conflicts"])
        self.assertTrue(diff["suggested_rewrite"])


if __name__=="__main__":
    unittest.main()
