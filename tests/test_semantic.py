"""Semantic ranking, vector reuse and asynchronous worker lifecycle without model loading."""
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

from src import webapp
from src.database import SQLiteStore
from src.embedding_cache import document_vectors
from src.retrieval import BM25Index, NeuralRetriever
from src.review_service import ReviewEngine, save_annotations
from src.reporting import report_csv, report_html
from src.semantic_jobs import SemanticJobs, fingerprint, write_json

PROJECT = Path(__file__).resolve().parents[1]
DOCS = [{"id":"A","document_id":"T","title":"Nghỉ","section":"1","text":"Nghỉ lễ Quốc khánh","synthetic":True},
        {"id":"B","document_id":"T","title":"Lương","section":"2","text":"Thanh toán tiền công","synthetic":True}]
CHANGE = {"id":"C1","change_name":"Quốc khánh","display_name":"Nghỉ lễ",
          "change_query":"nghỉ", "new_text":"nghỉ lễ", "old_text":"nghỉ","effective_date":"2026-01-01"}

def dataset(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name, rows in (("documents",DOCS),("changes",[CHANGE])):
        (folder / (name+".jsonl")).write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8")
    save_annotations(folder,[
        {"change_id":"C1","passage_id":"A","query_type":"change","label":"0",
         "label_source":"USER_REVIEW","reason":"Đã tự xem","adjudication_status":"user_reviewed"},
        {"change_id":"C1","passage_id":"B","query_type":"change","label":"0",
         "label_source":"WEAK_RULES","confidence":"0.3","reason":"Không trùng từ"}])

FAKE_WORKER = r'''
import json, sys, time
from pathlib import Path
directory = Path(sys.argv[1])
mode = sys.argv[2]
(directory / "ready").write_text("yes")
if mode in ("wait", "timeout"):
    while not (directory / "release").exists():
        time.sleep(.02)
if mode == "crash":
    (directory / "error.json").write_text(json.dumps({"error":"Model failed safely"}))
    sys.exit(1)
request = json.loads((directory / "request.json").read_text(encoding="utf-8"))
groups = [{**q,"results":[]} for q in request["queries"]]
(directory / "output.json").write_text(json.dumps({"groups":groups,"runtime":{"test_worker":True}}),encoding="utf-8")
'''

class FakeJobs(SemanticJobs):
    mode = "wait"
    def runtime(self):
        return {"available":True,"model":"BAAI/bge-m3","revision":"a"*40,"max_length":256}
    def command(self,directory,runtime):
        return [sys.executable,"-B","-c",FAKE_WORKER,str(directory),self.mode]

def await_status(jobs,job,states,timeout=10):
    start=time.monotonic()
    while time.monotonic()-start < timeout:
        result=jobs.status(job["job_id"],job["workspace_id"])
        if result["status"] in states: return result
        time.sleep(.02)
    raise AssertionError("Job did not reach "+str(states))

class VectorTests(unittest.TestCase):
    def test_atomic_progress_retries_windows_sharing_conflict(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/"progress.json"
            write_json(path,{"stage":"loading"})
            import os
            replace=os.replace
            attempts=[]
            def transient(source,target):
                attempts.append(True)
                if len(attempts)==1:
                    self.assertEqual(json.loads(path.read_text())["stage"],"loading")
                    raise PermissionError("Windows sharing conflict")
                return replace(source,target)
            with patch("src.semantic_jobs.os.replace",side_effect=transient):
                write_json(path,{"stage":"indexing"})
            self.assertEqual(json.loads(path.read_text())["stage"],"indexing")
            self.assertEqual(len(list(Path(temporary).glob("*.tmp"))),0)

    def test_vector_cache_content_revision_and_corruption(self):
        class Encoder:
            calls=0
            def get_sentence_embedding_dimension(self): return 2
            def encode(self,texts,**kwargs):
                self.calls+=1
                return np.array([[1.,0.] for _ in texts],dtype=np.float32)
        encoder=Encoder()
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)
            events=[]
            identity={"model":"test","revision":"a"*40,"max_length":256}
            first,info=document_vectors(encoder,DOCS,identity=identity,batch_size=1,cache_dir=directory,
                                       progress=lambda a,b:events.append((a,b)))
            self.assertEqual(events,[(0,2),(1,2),(2,2)])
            again,cached=document_vectors(encoder,DOCS,identity=identity,batch_size=2,cache_dir=directory)
            self.assertTrue(cached["hit"])
            self.assertEqual(encoder.calls,2)
            np.testing.assert_array_equal(first,again)
            changed=[dict(DOCS[0],text="Đã thay đổi"),DOCS[1]]
            _,different=document_vectors(encoder,changed,identity=identity,batch_size=2,cache_dir=directory)
            self.assertNotEqual(different["key"],info["key"])
            _,revision=document_vectors(encoder,DOCS,identity=dict(identity,revision="b"*40),batch_size=2,cache_dir=directory)
            self.assertNotEqual(revision["key"],info["key"])
            Path(info["path"]).write_bytes(b"not an npz")
            _,rebuilt=document_vectors(encoder,DOCS,identity=identity,batch_size=2,cache_dir=directory)
            self.assertFalse(rebuilt["hit"])
            self.assertEqual(rebuilt["rebuild_reason"],"unreadable_cache")

    def test_rrf_retains_evidence_and_deterministic_order(self):
        retriever=NeuralRetriever.__new__(NeuralRetriever)
        retriever.documents=DOCS
        retriever.vectors=np.array([[1.,0.],[0.,1.]],dtype=np.float32)
        retriever.bm25=BM25Index(DOCS)
        ranking,evidence=retriever.score_hybrid("nghỉ",vector=np.array([0.,1.]))
        self.assertEqual(ranking[0][0],"A")
        self.assertAlmostEqual(ranking[0][1],1/61+1/62)
        self.assertEqual(evidence["B"],{"bm25_score":0.0,"dense_score":1.0})
        with self.assertRaises(ValueError):
            retriever.score_hybrid("nghỉ",vector=np.array([0.,1.]),candidate_count=0)

    def test_semantic_candidates_preserve_human_labels_and_custom_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)
            dataset(folder)
            engine=ReviewEngine(folder)
            group=engine.search("C1",ranking=[("B",.03),("A",.02)],score_method="RRF",
                                score_details={"B":{"dense_score":.8,"bm25_score":0}})
            by_id={row["id"]:row for row in group["results"]}
            self.assertEqual(by_id["A"]["weak_label"],"0")
            self.assertEqual(by_id["A"]["label_source"],"USER_REVIEW")
            self.assertEqual(by_id["B"]["weak_label"],"uncertain")
            self.assertEqual(by_id["B"]["keyword_label"],"0")
            self.assertEqual(by_id["B"]["weak_confidence"],"")
            custom=engine.search("C1",query="tiền",ranking=[("A",.02)],score_method="RRF")
            self.assertIsNone(custom["change"])
            self.assertEqual(custom["results"][0]["weak_label"],"uncertain")

class JobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.folder=self.root/"data/public_hr_corpus"
        dataset(self.folder)
        self.store=SQLiteStore(self.root/"test.sqlite3")
        self.jobs=FakeJobs(self.root,PROJECT,self.store,threading.RLock())
    def tearDown(self):
        self.jobs.close()
        self.tmp.cleanup()
    def start(self):
        template={"id":uuid.uuid4().hex,"created_at":datetime.now(timezone.utc).isoformat(),
                  "dataset":self.folder.name,"workspace_id":self.folder.name,"workspace_name":"Kho A",
                  "title":"Kiểm thử","_top_k":5}
        return self.jobs.start(self.folder,ReviewEngine(self.folder).batch(),template,{})
    def release(self,job):
        (self.jobs.jobs[job["job_id"]]["directory"]/"release").write_text("yes")

    def test_completion_captures_workspace_and_input_version(self):
        job=self.start()
        self.release(job)
        result=await_status(self.jobs,job,{"completed","failed"})
        self.assertEqual(result["status"],"completed",result)
        run=result["run"]
        self.assertEqual(run["workspace_name"],"Kho A")
        self.assertEqual(run["input_hashes"],fingerprint(self.folder))
        self.assertEqual(run["method"],"BM25 + BGE-M3 (RRF)")
        self.assertEqual(self.store.review(run["id"])["runtime"],{"test_worker":True})
        self.assertIsNotNone(self.jobs.jobs[job["job_id"]]["process"].poll())

    @unittest.skipUnless(os.name == "nt", "Windows worker parent monitor")
    def test_worker_exits_when_parent_is_forcibly_stopped(self):
        import ctypes
        child_code="import sys; from src.semantic_worker import monitor_parent; monitor_parent(int(sys.argv[1]))"
        parent_code=("import subprocess,sys,time,os; from pathlib import Path; "
                     "child=subprocess.Popen([sys.executable,'-B','-c',sys.argv[2],str(os.getpid())],"
                     "stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); "
                     "Path(sys.argv[1]).write_text(str(child.pid)); time.sleep(30)")
        marker=self.root/"child.pid"
        parent=subprocess.Popen([sys.executable,"-B","-c",parent_code,str(marker),child_code],
                                cwd=PROJECT,creationflags=subprocess.CREATE_NO_WINDOW)
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
        kernel.OpenProcess.restype=ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
        kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        kernel.TerminateProcess.argtypes=[ctypes.c_void_p,ctypes.c_uint]
        handle=None
        try:
            deadline=time.monotonic()+5
            while not marker.exists() and time.monotonic()<deadline:
                time.sleep(.02)
            self.assertTrue(marker.exists(),"Parent did not start worker")
            handle=kernel.OpenProcess(0x00100000|0x0001,False,int(marker.read_text()))
            self.assertTrue(handle)
            time.sleep(.2)
            parent.terminate()
            parent.wait(timeout=5)
            self.assertEqual(kernel.WaitForSingleObject(handle,5000),0,"Worker stayed alive after parent exit")
        finally:
            if parent.poll() is None:
                parent.terminate()
                parent.wait(timeout=5)
            if handle:
                if kernel.WaitForSingleObject(handle,0)==258:
                    kernel.TerminateProcess(handle,5)
                kernel.CloseHandle(handle)

    def test_cancel_is_pinned_and_does_not_save_partial_report(self):
        job=self.start()
        self.assertIsNone(self.jobs.cancel(job["job_id"],"other"))
        self.assertIsNone(self.jobs.status(job["job_id"],"other"))
        with self.assertRaises(ValueError): self.start()
        with self.assertRaises(ValueError): self.jobs.assert_idle(self.folder.name)
        result=self.jobs.cancel(job["job_id"],job["workspace_id"])
        self.assertEqual(result["status"],"cancelled")
        self.assertIsNotNone(self.jobs.jobs[job["job_id"]]["process"].poll())
        self.assertEqual(self.store.reviews(self.folder.name),[])
        self.assertEqual(self.jobs.cancel(job["job_id"],job["workspace_id"])["status"],"cancelled")

    def test_changed_dataset_refuses_stale_result(self):
        job=self.start()
        with (self.folder/"documents.jsonl").open("a",encoding="utf-8") as stream: stream.write("\n")
        self.release(job)
        result=await_status(self.jobs,job,{"failed","completed"})
        self.assertEqual(result["status"],"failed")
        self.assertIn("thay đổi",result["error"])
        self.assertEqual(self.store.reviews(self.folder.name),[])

    def test_timeout_kills_worker_and_allows_next_run(self):
        self.jobs.timeout=.3
        job=self.start()
        result=await_status(self.jobs,job,{"failed"})
        self.assertIn("thời gian",result["error"])
        self.assertIsNotNone(self.jobs.jobs[job["job_id"]]["process"].poll())
        self.jobs.mode="done"
        self.jobs.timeout=10
        next_job=self.start()
        self.assertEqual(await_status(self.jobs,next_job,{"completed","failed"})["status"],"completed")

    def test_worker_failure_does_not_save_report(self):
        self.jobs.mode="crash"
        job=self.start()
        result=await_status(self.jobs,job,{"failed"})
        self.assertEqual(result["error"],"Model failed safely")
        self.assertEqual(self.store.reviews(self.folder.name),[])

class SemanticApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.folder=self.root/"data/public_hr_corpus"
        dataset(self.folder)
        self.store=SQLiteStore(self.root/"test.sqlite3")
        self.jobs=FakeJobs(self.root,PROJECT,self.store,webapp.APP_LOCK)
        self.patcher=patch.multiple(webapp,ROOT=self.root,WEB=PROJECT/"web",PUBLIC=self.folder,
            REAL=self.root/"data/real_hr",PRIVATE=self.root/"private_hr_docs",DEMO=self.root/"data/demo",
            STORE=self.store,ENGINE_CACHE={})
        self.patcher.start()
        self.job_patch=patch.object(webapp,"semantic_jobs",return_value=self.jobs)
        self.job_patch.start()
        class Quiet(webapp.Handler):
            def log_message(self,*args): pass
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Quiet)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url="http://127.0.0.1:"+str(self.server.server_port)
    def tearDown(self):
        self.jobs.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.job_patch.stop()
        self.patcher.stop()
        self.tmp.cleanup()
    def request(self,path,body=None):
        req=Request(self.url+path,data=json.dumps(body).encode() if body is not None else None,
                    headers={"Content-Type":"application/json"})
        try:
            with urlopen(req,timeout=5) as response: return response.status,json.loads(response.read())
        except HTTPError as error: return error.code,json.loads(error.read())
    def test_job_api_is_responsive_isolated_and_validates_before_start(self):
        wid=self.folder.name
        self.assertEqual(self.request("/api/review",{"method":"wrong"})[0],400)
        self.assertEqual(self.request("/api/review",{"method":"hybrid","change_ids":[]})[0],400)
        self.assertEqual(len(self.jobs.jobs),0)
        code,job=self.request("/api/review",{"workspace_id":wid,"method":"hybrid"})
        self.assertEqual(code,202,job)
        path="/api/semantic/jobs/"+job["job_id"]
        code,status=self.request("/api/status?workspace_id="+wid)
        self.assertEqual(code,200)
        self.assertEqual(status["semantic"]["active_job"]["job_id"],job["job_id"])
        self.assertEqual(self.request(path)[0],400)
        _,company=self.request("/api/workspaces",{"name":"Kho khác"})
        other=company["workspace"]["id"]
        self.assertEqual(self.request(path+"?workspace_id="+other)[0],404)
        self.assertEqual(self.request(path+"/cancel",{"workspace_id":other})[0],404)
        label={"workspace_id":wid,"change_id":"C1","passage_id":"A","query_type":"change","label":"1"}
        self.assertEqual(self.request("/api/label",label)[0],400)
        code,cancelled=self.request(path+"/cancel",{"workspace_id":wid})
        self.assertEqual(code,200)
        self.assertEqual(cancelled["status"],"cancelled")
        self.assertEqual(self.store.reviews(wid),[])

    def test_completed_job_persists_custom_query_context(self):
        self.jobs.mode="done"
        code,job=self.request("/api/search",{"workspace_id":self.folder.name,"method":"hybrid","query":"cần tìm"})
        self.assertEqual(code,202,job)
        result=await_status(self.jobs,job,{"completed","failed"})
        self.assertEqual(result["status"],"completed",result)
        self.assertIsNone(result["run"]["groups"][0]["change"])
        self.assertEqual(result["run"]["groups"][0]["query_type"],"custom")

class SemanticReportTests(unittest.TestCase):
    def test_reports_keep_semantic_method_and_evidence(self):
        row=dict(DOCS[0],rank=1,score=.03,score_method="RRF",bm25_score=1.2,dense_score=.7,
                 weak_label="uncertain",weak_reason="Cần đọc")
        run={"id":"r","created_at":"2026-12-06","title":"Rà soát","dataset":"T","method":"BM25 + BGE-M3 (RRF)",
             "groups":[{"query":"nghỉ","query_type":"custom","change":None,"results":[row]}],
             "runtime":{"encoder":{"model":"BAAI/bge-m3","revision":"a"*40,"max_length":256},
                        "scores_note":"Không phải xác suất"},"input_hashes":{"documents.jsonl":"abc"}}
        html=report_html(run).decode()
        self.assertIn("RRF 0.03",html)
        self.assertIn("cosine 0.7",html)
        self.assertIn("a"*40,html)
        self.assertIn("abc",html)
        data=list(csv.DictReader(io.StringIO(report_csv(run).decode("utf-8-sig"))))[0]
        self.assertEqual(data["score_method"],"RRF")
        self.assertEqual(data["dense_score"],"0.7")
        self.assertEqual(data["encoder_model"],"BAAI/bge-m3")
        self.assertEqual(data["encoder_max_length"],"256")

if __name__=="__main__":
    unittest.main()
