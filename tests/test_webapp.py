"""End-to-end API checks run against isolated temporary documents and SQLite."""
import base64
import csv
import io
import json
import tempfile
import threading
import unittest
import unicodedata
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src import webapp
from src.database import SQLiteStore
from src.review_service import ReviewEngine, merge_labels, save_annotations
from src.reporting import report_csv, report_html
from src.weak_label import make_rows, normalize

PROJECT = Path(__file__).resolve().parents[1]


class QuietHandler(webapp.Handler):
    def log_message(self, *args):
        pass


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.public = root / "data/public_hr_corpus"
        self.real = root / "data/real_hr"
        self.private = root / "private_hr_docs"
        self.public.mkdir(parents=True)
        self.private.mkdir()
        self.changes = [json.loads(line) for line in
                        (PROJECT / "data/public_hr_corpus/changes.jsonl").read_text(encoding="utf-8-sig").splitlines()][:2]
        self.docs = [
            {"id":"T1", "document_id":"TEST", "title":"Tài liệu kiểm thử", "section":"Nghỉ lễ",
             "text":"Người lao động nghỉ Quốc khánh ngày 02 tháng 9 và ngày liền kề.",
             "synthetic":True, "source_document_status":"draft", "source_url":"https://example.org/policy"},
            {"id":"T2", "document_id":"TEST", "title":"Tài liệu kiểm thử", "section":"Nghỉ việc",
             "text":"Đơn phương chấm dứt hợp đồng cần báo trước theo loại hợp đồng.",
             "synthetic":True}]
        for name, rows in (("documents", self.docs), ("changes", self.changes)):
            (self.public / (name + ".jsonl")).write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        save_annotations(self.public, make_rows(self.changes, self.docs))
        self.store = SQLiteStore(root / "test.sqlite3")
        self.patcher = patch.multiple(webapp, ROOT=root, WEB=PROJECT/"web",
                                      PUBLIC=self.public, REAL=self.real, PRIVATE=self.private,
                                      DEMO=root/"demo", STORE=self.store, ENGINE_CACHE={})
        self.patcher.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.patcher.stop()
        self.tmp.cleanup()

    def request(self, path, body=None, raw=False):
        request = Request(self.url+path, data=json.dumps(body).encode() if body is not None else None,
                          headers={"Content-Type":"application/json"})
        try:
            with urlopen(request, timeout=10) as response:
                content = response.read()
                return response.status, content if raw else json.loads(content)
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def batch(self):
        status, run = self.request("/api/review", {"top_k":5})
        self.assertEqual(status, 200, run)
        return run

    def test_batch_history_and_standalone_exports(self):
        run = self.batch()
        self.assertEqual(len(run["groups"]), 2)
        self.assertEqual(run["mode"], "public")
        status, history = self.request("/api/reviews")
        self.assertEqual(history[0]["id"], run["id"])
        # Stored in SQLite, surviving a new storage object.
        self.assertEqual(SQLiteStore(self.store.path).review(run["id"])["groups"], run["groups"])
        _, csv_bytes = self.request("/api/reviews/"+run["id"]+"/csv", raw=True)
        rows = list(csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"))))
        self.assertTrue(rows)
        self.assertIn("label_status", rows[0])
        self.assertIn("source_document_status", rows[0])
        _, html = self.request("/api/reviews/"+run["id"]+"/html", raw=True)
        self.assertIn("dự thảo".encode(), html)
        self.assertIn("Cũ".encode(), html)
        self.assertIn("Mới".encode(), html)

    def test_labels_use_review_context_and_update_saved_report(self):
        run = self.batch()
        group = run["groups"][0]
        row = group["results"][0]
        status, result = self.request("/api/label", {"review_id":run["id"],
            "change_id":group["change"]["id"], "query_type":group["query_type"],
            "passage_id":row["id"], "label":"uncertain", "reason":"Cần kiểm tra phiên bản."})
        self.assertEqual(status,200,result)
        stored = self.store.review(run["id"])["groups"][0]["results"][0]
        self.assertEqual(stored["label_source"],"USER_REVIEW")
        self.assertEqual(stored["weak_reason"],"Cần kiểm tra phiên bản.")
        self.assertEqual(stored["weak_confidence"],"")
        # The same passage under a different query must keep its own label.
        other = webapp.engine(self.public).labels[(group["change"]["id"],row["id"],"verbatim")]
        self.assertNotEqual(other["label_source"],"USER_REVIEW")

    def test_custom_query_does_not_inherit_change_labels(self):
        status, data = self.request("/api/search", {"change_id":self.changes[0]["id"],
                                                   "query":"Quốc khánh","top_k":5})
        self.assertEqual(status,200,data)
        self.assertEqual(data["query_type"],"custom")
        self.assertIsNone(data["change"])
        self.assertTrue(all("weak_label" not in row for row in data["results"]))
        _, data = self.request("/api/search", {"query":"qwertyzxcvbnmm"})
        self.assertEqual(data["results"],[])

    def test_upload_auto_labels_and_reingest_keeps_manual_review(self):
        status, created = self.request("/api/workspaces", {"name":"Công ty thử nhập"})
        self.assertEqual(status,201,created)
        company_folder = webapp.workspaces().folder(created["workspace"])
        encoded = base64.b64encode("Chính sách nghỉ Quốc khánh hưởng nguyên lương.".encode()).decode()
        status, uploaded = self.request("/api/upload", {"name":"noiquy.txt","data":encoded})
        self.assertEqual(status,200,uploaded)
        _, duplicate = self.request("/api/upload", {"name":"noiquy.txt","data":encoded})
        self.assertTrue(duplicate["duplicate"])
        status, data = self.request("/api/ingest", {})
        self.assertEqual(status,200,data)
        self.assertEqual(data["files"],1)
        self.assertEqual(data["pairs"],4)
        run = self.batch()
        group, row = run["groups"][0], run["groups"][0]["results"][0]
        self.request("/api/label", {"review_id":run["id"],"change_id":group["change"]["id"],
            "query_type":"change","passage_id":row["id"],"label":"1","reason":"Ghi chú đã xem."})
        status, data = self.request("/api/ingest", {})
        self.assertEqual(status,200,data)
        self.assertEqual(data["preserved_reviews"],1)
        self.assertTrue(list((company_folder/"backups").glob("*/annotation_pairs.csv")))
        self.assertEqual(webapp.engine(company_folder).labels[
            (group["change"]["id"],row["id"],"change")]["reason"],"Ghi chú đã xem.")

    def test_empty_or_broken_files_do_not_replace_existing_dataset(self):
        _, created = self.request("/api/workspaces", {"name":"Công ty thử lỗi tệp"})
        private = webapp.workspaces().upload_folder(created["workspace"])
        private.mkdir(parents=True)
        (private/"scan.txt").write_text("",encoding="utf-8")
        status, error = self.request("/api/ingest", {})
        self.assertEqual(status,400,error)
        _, status_data = self.request("/api/status")
        self.assertEqual(status_data["mode"],"real")
        self.assertEqual(status_data["documents"],0)
        (private/"valid.txt").write_text("Quốc khánh được nghỉ hưởng nguyên lương.",encoding="utf-8")
        _, data = self.request("/api/ingest",{})
        self.assertEqual(len(data["warnings"]),1)
        self.assertEqual(data["files"],1)

    def test_stale_review_cannot_relabel_changed_passage(self):
        run = self.batch()
        row = run["groups"][0]["results"][0]
        self.docs[0]["text"] = "Nội dung đã được cập nhật."
        (self.public/"documents.jsonl").write_text(
            "".join(json.dumps(r)+"\n" for r in self.docs),encoding="utf-8")
        status, error = self.request("/api/label", {"review_id":run["id"],
            "change_id":self.changes[0]["id"],"query_type":"change",
            "passage_id":row["id"],"label":"1"})
        self.assertEqual(status,409,error)

    def test_input_errors_and_static_page(self):
        self.assertEqual(self.request("/api/upload",{"name":"x.exe","data":"YQ=="})[0],400)
        self.assertEqual(self.request("/api/upload",{"name":"x.txt","data":"%%%"})[0],400)
        self.assertEqual(self.request("/api/search",[])[0],400)
        self.assertEqual(self.request("/api/reviews/"+"0"*32)[0],404)
        status, page = self.request("/",raw=True)
        self.assertEqual(status,200)
        self.assertIn(b'id="batch"',page)
        self.assertEqual(self.request("/../src/webapp.py")[0],404)


    def create_company(self, name):
        status, result = self.request("/api/workspaces", {"name":name})
        self.assertEqual(status,201,result)
        return result["workspace"]["id"]

    def upload_company(self, wid, text):
        status, result = self.request("/api/upload", {"workspace_id":wid, "name":"noiquy.txt",
            "data":base64.b64encode(text.encode()).decode()})
        self.assertEqual(status,200,result)
        status, result = self.request("/api/ingest", {"workspace_id":wid})
        self.assertEqual(status,200,result)

    def test_company_sources_search_and_history_are_separate(self):
        a=self.create_company("Công ty A")
        self.upload_company(a, "Quốc khánh nghỉ theo chính sách riêng MARKER_A.")
        _, run_a=self.request("/api/review", {"workspace_id":a})
        b=self.create_company("Công ty B")
        self.upload_company(b, "Quốc khánh nghỉ theo chính sách riêng MARKER_B.")
        _, run_b=self.request("/api/review", {"workspace_id":b})
        self.assertEqual(run_a["workspace_name"],"Công ty A")
        for wid, marker in ((a,"MARKER_A"),(b,"MARKER_B")):
            _, found=self.request("/api/search", {"workspace_id":wid,"query":"Quốc khánh"})
            self.assertTrue(found["results"])
            self.assertTrue(all(marker in row["text"] for row in found["results"]))
            _, status=self.request("/api/status?workspace_id="+wid)
            self.assertEqual(status["documents"],1)
            self.assertTrue(all(doc["id"] != "TEST" for doc in status["source_documents"]))
            _, history=self.request("/api/reviews?workspace_id="+wid)
            self.assertTrue(all(row["dataset"]==wid for row in history))
        _, public=self.request("/api/status?workspace_id="+self.public.name)
        self.assertEqual(public["documents"],2)
        # A report cannot be opened accidentally under B's selected context.
        self.assertEqual(self.request("/api/reviews/"+run_a["id"]+"?workspace_id="+b)[0],404)
        _, csv_bytes=self.request("/api/reviews/"+run_b["id"]+"/csv?workspace_id="+b,raw=True)
        self.assertIn("Công ty B",csv_bytes.decode("utf-8-sig"))

    def test_company_labels_cannot_cross_even_with_same_passage_id(self):
        a=self.create_company("Kho A")
        text="Chính sách nghỉ Quốc khánh hưởng nguyên lương."
        self.upload_company(a,text)
        _, run_a=self.request("/api/review", {"workspace_id":a})
        b=self.create_company("Kho B")
        self.upload_company(b,text)
        group=run_a["groups"][0]; passage=group["results"][0]
        body={"workspace_id":a,"review_id":run_a["id"],"change_id":group["change"]["id"],
              "query_type":"change","passage_id":passage["id"],"label":"uncertain","reason":"Chỉ thuộc A"}
        self.assertEqual(self.request("/api/label",{**body,"workspace_id":b})[0],409)
        self.assertEqual(self.request("/api/label",body)[0],200)
        manager=webapp.workspaces()
        pair=(group["change"]["id"],passage["id"],"change")
        self.assertEqual(webapp.engine(manager.folder(manager.get(a))).labels[pair]["reason"],"Chỉ thuộc A")
        self.assertNotEqual(webapp.engine(manager.folder(manager.get(b))).labels[pair]["label_source"],"USER_REVIEW")

    def test_archive_restore_keeps_documents_labels_and_reports(self):
        a=self.create_company("Công ty lưu trữ")
        self.upload_company(a,"Quốc khánh nghỉ hưởng nguyên lương.")
        _, run=self.request("/api/review",{"workspace_id":a})
        folder=webapp.workspaces().folder(webapp.workspaces().get(a))
        content=(folder/"documents.jsonl").read_bytes()
        status, archived=self.request("/api/workspaces/archive",{"workspace_id":a,"archived":True})
        self.assertEqual(status,200,archived)
        self.assertNotEqual(archived["active_id"],a)
        self.assertEqual((folder/"documents.jsonl").read_bytes(),content)
        self.assertEqual(self.request("/api/ingest",{"workspace_id":a})[0],400)
        self.assertEqual(self.request("/api/reviews/"+run["id"]+"?workspace_id="+a)[0],200)
        self.request("/api/workspaces/archive",{"workspace_id":a,"archived":False})
        self.assertEqual(self.request("/api/workspaces/select",{"workspace_id":a})[0],200)
        _, status=self.request("/api/status?workspace_id="+a)
        self.assertEqual(status["documents"],1)

    def test_selection_persists_and_explicit_workspace_wins_over_default(self):
        from src.workspaces import WorkspaceManager
        a=self.create_company("Công ty thứ nhất")
        b=self.create_company("Công ty thứ hai")
        self.request("/api/workspaces/select",{"workspace_id":a})
        fresh=WorkspaceManager(webapp.ROOT,SQLiteStore(self.store.path),self.public,webapp.DEMO,self.real,self.private)
        self.assertEqual(fresh.default_id(),a)
        _, status=self.request("/api/status?workspace_id="+b)
        self.assertEqual(status["workspace_id"],b)
        self.assertEqual(status["documents"],0)
        self.assertEqual(self.request("/api/search",{"workspace_id":b,"query":"Quốc khánh"})[0],400)

    def test_sample_upload_blocked_and_company_validation(self):
        encoded=base64.b64encode(b"test").decode()
        self.assertEqual(self.request("/api/upload",{"workspace_id":self.public.name,"name":"x.txt","data":encoded})[0],400)
        self.assertEqual(self.request("/api/workspaces",{"name":"  "})[0],400)
        self.create_company("Tên trùng")
        self.assertEqual(self.request("/api/workspaces",{"name":"TÊN TRÙNG"})[0],400)
        self.assertEqual(self.request("/api/status?workspace_id=../../outside")[0],400)

    def test_legacy_uploads_registered_in_place_and_not_mixed_with_companies(self):
        (self.private/"old.txt").write_text("Quốc khánh theo kho cũ.",encoding="utf-8")
        manager=webapp.workspaces()
        self.assertIsNotNone(manager.get(self.real.name))
        a=self.create_company("Kho mới")
        self.upload_company(a,"Quốc khánh theo kho mới.")
        status,_=self.request("/api/ingest",{"workspace_id":self.real.name})
        self.assertEqual(status,200)
        _, result=self.request("/api/search",{"workspace_id":self.real.name,"query":"Quốc khánh"})
        self.assertTrue(all("kho cũ" in row["text"] for row in result["results"]))
        self.assertTrue((self.private/"old.txt").exists())


    def test_selected_changes_validate_scope_without_saving_invalid_runs(self):
        key = self.changes[1]["id"]
        status, run = self.request("/api/review", {"change_ids": [key]})
        self.assertEqual(status, 200, run)
        self.assertEqual([g["change"]["id"] for g in run["groups"]], [key])
        self.assertIn("nhóm đã chọn", run["title"])
        for invalid in ([], "all", 12, ["missing"], [key, key], [None], [{}]):
            status, error = self.request("/api/review", {"change_ids": invalid})
            self.assertEqual(status, 400, (invalid, error))
        _, history = self.request("/api/reviews")
        self.assertEqual(len(history), 1)
        _, exported = self.request("/api/reviews/" + run["id"] + "/html", raw=True)
        text = exported.decode()
        self.assertIn("Tóm tắt lượt rà soát", text)
        self.assertIn("Nguồn điều khoản cũ", text)
        self.assertIn(self.changes[1]["old_source_url"].replace("&", "&amp;"), text)
        self.assertNotIn(self.changes[0]["old_text"], text)

    def test_intake_tracks_partial_failure_and_blocks_pending_files(self):
        wid = self.create_company("Công ty bộ tài liệu")
        for name, content in (("nghile.txt", "Quốc khánh nghỉ hưởng nguyên lương.".encode()),
                              ("hopdong.txt", "Đơn phương chấm dứt hợp đồng cần báo trước.".encode()),
                              ("hong.docx", b"this is not a docx archive")):
            status, uploaded = self.request("/api/upload", {
                "workspace_id": wid, "name": name,
                "data": base64.b64encode(content).decode()})
            self.assertEqual(status, 200, uploaded)
        _, state = self.request("/api/status?workspace_id=" + wid)
        self.assertEqual(state["intake"]["pending"], 3)
        status, result = self.request("/api/ingest", {"workspace_id": wid})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["files"], 2)
        self.assertEqual(len(result["warnings"]), 1)
        self.assertEqual(len(result["file_results"]), 3)
        _, state = self.request("/api/status?workspace_id=" + wid)
        self.assertEqual((state["intake"]["indexed"], state["intake"]["failed"],
                          state["intake"]["pending"]), (2, 1, 0))
        code, partial_run = self.request("/api/review", {"workspace_id": wid})
        self.assertEqual(code, 200)
        self.assertEqual(partial_run["intake"]["failed"], 1)
        _, partial_html = self.request("/api/reviews/" + partial_run["id"] + "/html?workspace_id=" + wid, raw=True)
        self.assertIn("hong.docx", partial_html.decode())
        _, partial_csv = self.request("/api/reviews/" + partial_run["id"] + "/csv?workspace_id=" + wid, raw=True)
        self.assertIn("intake_failed_files", partial_csv.decode("utf-8-sig"))
        self.assertIn("hong.docx", partial_csv.decode("utf-8-sig"))
        self.request("/api/upload", {"workspace_id": wid, "name": "new.txt",
                     "data": base64.b64encode("Quốc khánh theo quy chế mới.".encode()).decode()})
        status, error = self.request("/api/review", {"workspace_id": wid})
        self.assertEqual(status, 400, error)
        self.assertIn("chưa phân tích", error["error"])
        self.assertEqual(self.request("/api/search", {"workspace_id": wid,
                                                     "query": "Quốc khánh"})[0], 400)
        self.assertEqual(self.request("/api/ingest", {"workspace_id": wid})[0], 200)
        self.assertEqual(self.request("/api/review", {"workspace_id": wid})[0], 200)

    def test_failed_reimport_preserves_data_and_records_file_error(self):
        wid = self.create_company("Công ty giữ dữ liệu")
        self.upload_company(wid, "Quốc khánh nghỉ hưởng nguyên lương.")
        manager = webapp.workspaces()
        workspace = manager.get(wid)
        dataset = manager.folder(workspace) / "documents.jsonl"
        original = dataset.read_bytes()
        (manager.upload_folder(workspace) / "noiquy.txt").write_bytes(b"\xff\xfe\xfa")
        status, error = self.request("/api/ingest", {"workspace_id": wid})
        self.assertEqual(status, 400, error)
        self.assertEqual(dataset.read_bytes(), original)
        _, state = self.request("/api/status?workspace_id=" + wid)
        self.assertEqual(state["intake"]["failed"], 1)
        self.assertTrue(state["intake"]["files"][0]["error"])
        self.assertEqual(self.request("/api/review", {"workspace_id": wid})[0], 400)

    def test_zero_matches_report_keeps_scope_and_avoids_compliance_claim(self):
        status, found = self.request("/api/search", {"query": "qwertyzxcvbnmm"})
        self.assertEqual(status, 200, found)
        self.assertEqual(found["results"], [])
        _, exported = self.request("/api/reviews/" + found["review_id"] + "/html", raw=True)
        text = exported.decode()
        self.assertIn("1 truy vấn", text)
        self.assertIn("0 đoạn khác nhau", text)
        self.assertIn("không phải xác nhận tuân thủ", text)



    def test_new_company_uses_versioned_master_and_report_keeps_provenance(self):
        import shutil
        target = webapp.ROOT / "data/legal_catalog"
        target.mkdir(parents=True)
        for name in ("current.jsonl", "catalog.json"):
            shutil.copyfile(PROJECT / "data/legal_catalog" / name, target / name)
        wid = self.create_company("Doanh nghiệp danh mục mới")
        self.upload_company(wid, "Quy định lương tối thiểu vùng và thang bảng lương.")
        _, state = self.request("/api/status?workspace_id=" + wid)
        self.assertEqual(state["changes"], 120)
        self.assertEqual(state["catalog"]["as_of"], "2026-12-06")
        self.assertFalse(state["catalog"]["requires_refresh"])
        _, run = self.request("/api/review", {"workspace_id": wid, "change_ids":["VN-HR-010"]})
        self.assertEqual(run["catalog"]["version"], "2026.12.06")
        self.assertEqual(run["groups"][0]["change"]["id"], "VN-HR-010")
        self.assertTrue(run["groups"][0]["results"])
        _, html = self.request("/api/reviews/" + run["id"] + "/html?workspace_id=" + wid, raw=True)
        self.assertIn("2026.12.06", html.decode())
        self.assertIn("399/2026", html.decode())
        _, csv = self.request("/api/reviews/" + run["id"] + "/csv?workspace_id=" + wid, raw=True)
        self.assertIn("catalog_checked_on", csv.decode("utf-8-sig"))
        self.assertIn("2026-12-06", csv.decode("utf-8-sig"))

    def test_expired_catalog_blocks_new_runs_but_keeps_saved_reports(self):
        run = self.batch()
        with patch.object(webapp, "catalog_snapshot", return_value={"requires_refresh":True}):
            self.assertEqual(self.request("/api/review", {})[0], 400)
            self.assertEqual(self.request("/api/search", {"query":"Quốc khánh"})[0], 400)
        self.assertEqual(self.request("/api/reviews/" + run["id"])[0], 200)

    def test_sqlite_nine_tables_wal_and_audit_trail(self):
        wid = self.create_company("Công ty CSDL SQLite")
        self.upload_company(wid, "Điều 9. Nghỉ Quốc khánh 01 ngày (02/9).")
        _, stats = self.request("/api/database/stats?workspace_id=" + wid)
        self.assertEqual(stats["table_count"], 9)
        self.assertEqual(str(stats["journal_mode"]).lower(), "wal")
        self.assertTrue(stats["foreign_keys"])
        self.assertGreaterEqual(len(stats["uploaded_files"]), 1)
        self.assertTrue(stats["uploaded_files"][0]["sha256"])
        _, run = self.request("/api/review", {"workspace_id": wid, "change_ids": ["VN-HR-001"]})
        pid = run["groups"][0]["results"][0]["id"]
        status1, res1 = self.request("/api/label", {
            "workspace_id": wid, "review_id": run["id"], "change_id": "VN-HR-001",
            "query_type": "change", "passage_id": pid, "label": "1",
            "reason": "Chuyên viên đánh dấu cần sửa", "reviewer_role": "reviewer",
        })
        self.assertEqual(status1, 200, res1)
        status2, res2 = self.request("/api/label", {
            "workspace_id": wid, "review_id": run["id"], "change_id": "VN-HR-001",
            "query_type": "change", "passage_id": pid, "label": "1",
            "reason": "Pháp chế phê duyệt sửa lên 02 ngày", "reviewer_role": "approver",
        })
        self.assertEqual(status2, 200, res2)
        self.assertEqual(res2["annotation"]["adjudication_status"], "legal_approved")
        _, stats_after = self.request("/api/database/stats?workspace_id=" + wid)
        audits = stats_after["recent_audits"]
        self.assertEqual(len(audits), 2)
        self.assertEqual(audits[0]["annotator_id"], "LEGAL_APPROVER")
        self.assertEqual(audits[1]["annotator_id"], "WEB_USER")

    def test_docx_export_backup_compare_and_analytics(self):
        import sqlite3
        import zipfile

        wid = self.create_company("Công ty Upgrade Test")
        self.upload_company(
            wid,
            "CHƯƠNG II. NGHỈ LỄ VÀ THUẾ\n"
            "Điều 9. Nghỉ lễ Quốc khánh: Nhân viên được nghỉ hưởng nguyên lương ngày Quốc khánh 01 ngày (02/9).\n",
        )
        st_r1, run1 = self.request("/api/review", {
            "workspace_id": wid, "query_type": "change", "top_k": 5,
            "change_ids": ["VN-HR-001"],
        })
        self.assertEqual(st_r1, 200, run1)
        # 1. Word (.docx) export
        with urlopen(f"{self.url}/api/reviews/{run1['id']}/docx?only_relevant=1&workspace_id={wid}") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("wordprocessingml", resp.headers.get("Content-Type", ""))
            docx_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            xml_text = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("ACTION PLAN", xml_text)
        self.assertIn("CHUYÊN VIÊN RÀ SOÁT", xml_text)

        # 2. Online SQLite WAL-safe backup
        with urlopen(f"{self.url}/api/database/backup") as resp:
            self.assertEqual(resp.status, 200)
            db_bytes = resp.read()
        self.assertTrue(db_bytes.startswith(b"SQLite format 3\x00"))
        with tempfile.TemporaryDirectory() as tmpdir:
            bk_path = Path(tmpdir) / "bk.sqlite3"
            bk_path.write_bytes(db_bytes)
            con = sqlite3.connect(bk_path)
            try:
                tbls = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            finally:
                con.close()
        self.assertIn("label_audit_logs", tbls)
        self.assertIn("uploaded_files", tbls)

        # 3. Review comparison (Before vs. After marking approved)
        pid = run1["groups"][0]["results"][0]["id"]
        self.request("/api/label", {
            "workspace_id": wid, "review_id": run1["id"], "change_id": "VN-HR-001",
            "query_type": "change", "passage_id": pid, "label": "1",
            "reason": "Cần sửa lên 02 ngày", "reviewer_role": "approver",
        })
        st_r2, run2 = self.request("/api/review", {
            "workspace_id": wid, "query_type": "change", "top_k": 5,
            "change_ids": ["VN-HR-001"],
        })
        self.assertEqual(st_r2, 200, run2)
        st_cmp, cmp_data = self.request(
            f"/api/reviews/compare?workspace_id={wid}&base_id={run1['id']}&target_id={run2['id']}"
        )
        self.assertEqual(st_cmp, 200, cmp_data)
        self.assertIn("summary", cmp_data)
        self.assertIn("topics", cmp_data)

        # 4. Live Analytics (domain breakdown + 2-tier approval funnel)
        st_an, an_data = self.request(f"/api/analytics?workspace_id={wid}")
        self.assertEqual(st_an, 200, an_data)
        self.assertGreaterEqual(len(an_data["domains"]), 1)
        self.assertEqual(an_data["funnel"]["tier2_approved"], 1)




class LabelAndReportTests(unittest.TestCase):
    def test_ingested_text_is_normalized_before_ids_are_reviewed(self):
        from src.ingest import passages_for
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"policy.txt").write_text(unicodedata.normalize("NFD","Đơn phương chấm dứt hợp đồng."),encoding="utf-8")
            docs = passages_for(root/"policy.txt",root,1200)
            self.assertTrue(unicodedata.is_normalized("NFC",docs[0]["text"]))
            self.assertIn("Đơn phương",docs[0]["text"])

    def test_cli_label_generation_preserves_existing_user_file(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"reviewed.csv"
            original="label_source,annotator_id\nUSER_REVIEW,WEB_USER\n"
            output.write_text(original,encoding="utf-8")
            result=subprocess.run([sys.executable,"-B","-X","utf8","-m","src.weak_label",
                "--data",str(PROJECT/"data/public_hr_corpus"),"--output",str(output)],
                cwd=PROJECT,capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"),original)

    def test_vietnamese_d_and_word_boundaries(self):
        self.assertEqual(normalize("đơn phương"),"don phuong")
        text = "Đơn phương chấm dứt hợp đồng"
        self.assertEqual(normalize(text),normalize(unicodedata.normalize("NFD",text)))
        change = {"id":"VN-HR-002","change_query":text,"new_text":text}
        doc = {"id":"D","document_id":"S","title":"","section":"","text":text}
        self.assertTrue(all(r["label"]=="1" for r in make_rows([change],[doc])))

    def test_changed_document_does_not_keep_old_manual_label(self):
        change = {"id":"VN-HR-001","change_query":"Quốc khánh","new_text":"Quốc khánh"}
        doc = {"id":"D","document_id":"S","title":"","section":"","text":"Quốc khánh"}
        old = make_rows([change],[doc])
        old[0].update(label_source="USER_REVIEW",reason="old")
        changed = dict(doc,text="Hồ sơ tuyển dụng")
        merged = merge_labels([change],[changed],old,[doc],[change])
        self.assertNotEqual(merged[0]["label_source"],"USER_REVIEW")

    def test_report_html_escapes_and_csv_neutralizes_formulas(self):
        row = {"id":"D","rank":1,"score":1,"text":"=HYPERLINK(1)","title":"<script>x</script>",
               "source_url":"javascript:alert(1)"}
        run = {"id":"x","created_at":"today","dataset":"test","groups":[
            {"query":"<img>","query_type":"custom","change":None,"results":[row]}]}
        html = report_html(run).decode()
        self.assertNotIn("<script>",html)
        self.assertNotIn('href="javascript:',html)
        rows = list(csv.DictReader(io.StringIO(report_csv(run).decode("utf-8-sig"))))
        self.assertTrue(rows[0]["text"].startswith("'="))


if __name__ == "__main__":
    unittest.main()

