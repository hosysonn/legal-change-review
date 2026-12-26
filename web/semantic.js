// On-demand semantic review. Selecting a method never starts the model.
let semanticAvailable = false, semanticJob = null, semanticWatching = false;
let pendingSemanticJob = null, semanticResumeQueued = false, semanticCancelPending = false;

async function semanticApi(job, cancel = false) {
  const path = "/api/semantic/jobs/" + encodeURIComponent(job.job_id);
  const response = await fetch(path + (cancel ? "/cancel" : "?workspace_id=" + encodeURIComponent(job.workspace_id)),
    cancel ? {method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({workspace_id:job.workspace_id})} : {});
  const data = await response.json();
  if (!response.ok) { const error = new Error(data.error || "Không đọc được lượt BGE-M3."); error.status = response.status; throw error; }
  return data;
}
function renderSemanticJob(job) {
  const panel = $("semanticProgress");
  panel.hidden = !job;
  if (!job) return;
  const p = job.progress || {}, terminal = ["completed","cancelled","failed"].includes(job.status);
  const titles = {starting:"Đang khởi chạy BGE-M3…",loading:"Đang nạp mô hình BGE-M3…",
    indexing:"Đang mã hóa tài liệu",searching:"Đang đối chiếu ngữ nghĩa",finishing:"Đang lưu báo cáo và kết thúc tiến trình…"};
  $("semanticStage").textContent = semanticCancelPending && !terminal ? "Đang dừng tiến trình…" :
    job.status === "completed" ? "Đã hoàn tất · tiến trình BGE-M3 đã thoát" :
    job.status === "cancelled" ? "Đã dừng · tiến trình BGE-M3 đã thoát" :
    job.status === "failed" ? "Chưa hoàn tất · tiến trình BGE-M3 đã thoát" : titles[p.stage] || "Đang xử lý…";
  const detail = terminal ? (job.status === "completed" ? "Báo cáo đã lưu. RAM của tiến trình mô hình đã được trả về hệ điều hành." : job.error || "Không lưu báo cáo dở.") :
    (p.total && ["indexing","searching"].includes(p.stage) ? p.done + " / " + p.total + (p.stage === "indexing" ? " đoạn" : " truy vấn") + " · " : "") +
    Math.round(p.elapsed_seconds || 0) + " giây · Bạn có thể dừng lượt này.";
  $("semanticDetail").textContent = detail;
  const bar = $("semanticBar");
  if (terminal) { bar.max = 1; bar.value = job.status === "completed" ? 1 : 0; }
  else if (p.total && ["indexing","searching"].includes(p.stage)) { bar.max = p.total; bar.value = p.done; }
  else bar.removeAttribute("value");
  $("cancelSemantic").hidden = terminal;
  $("cancelSemantic").disabled = semanticCancelPending;
}
function syncSemanticControls() {
  const select = $("retrievalMethod");
  select.disabled = busy;
  select.querySelector('[value="hybrid"]').disabled = !semanticAvailable;
  $("semanticHint").textContent = select.value === "hybrid" ?
    "BGE-M3 chỉ chạy khi bấm tìm hoặc rà soát, có thể dùng vài GB RAM. Có tiến độ và nút dừng; tiến trình thoát sau mỗi lượt để trả RAM." :
    semanticAvailable ? "BM25 tìm theo từ khóa, chạy nhanh và ít tốn RAM. Chọn BGE-M3 để tìm thêm theo ngữ nghĩa." :
    "BM25 tìm theo từ khóa và ít tốn RAM. BGE-M3 chưa được cấu hình trên máy này.";
  if (pendingSemanticJob && !busy && !semanticWatching && !semanticResumeQueued) {
    semanticResumeQueued = true;
    queueMicrotask(() => { semanticResumeQueued = false; resumeSemanticIfNeeded(); });
  }
}
function updateSemanticStatus(info) {
  semanticAvailable = Boolean(info?.available);
  pendingSemanticJob = info?.active_job || null;
  syncSemanticControls();
}
function resetSemanticView() {
  $("retrievalMethod").value = "bm25";
  semanticJob = pendingSemanticJob = null;
  renderSemanticJob(null);
}
async function watchSemanticJob(job) {
  semanticWatching = true;
  semanticJob = job;
  pendingSemanticJob = null;
  try {
    while (true) {
      renderSemanticJob(semanticJob);
      if (semanticJob.status === "completed") return semanticJob.run;
      if (["cancelled","failed"].includes(semanticJob.status)) throw new Error(semanticJob.error || "Lượt BGE-M3 đã dừng.");
      await new Promise(resolve => setTimeout(resolve, 1000));
      try { semanticJob = await semanticApi(job); }
      catch (error) {
        if (error.status && error.status < 500) throw error;
        $("semanticDetail").textContent = "Đang kết nối lại để nhận tiến độ. Mô hình có thể vẫn đang xử lý; nút Dừng vẫn dùng được khi kết nối trở lại.";
        await new Promise(resolve => setTimeout(resolve, 2000));
      }
    }
  } finally { semanticWatching = false; }
}
async function resumeSemanticIfNeeded() {
  if (busy || semanticWatching || !pendingSemanticJob || pendingSemanticJob.workspace_id !== activeWorkspace) return;
  const job = pendingSemanticJob;
  pendingSemanticJob = null;
  busy = true; syncControls();
  $("results").setAttribute("aria-busy","true");
  try { await acceptReviewRun(await watchSemanticJob(job)); notify(""); }
  catch (error) { notify(error.message); $("summary").textContent = error.message; }
  finally { busy = false; syncControls(); $("results").setAttribute("aria-busy","false"); }
}
document.getElementById("retrievalMethod").addEventListener("change",syncSemanticControls);
document.getElementById("cancelSemantic").addEventListener("click",async () => {
  if (!semanticJob || semanticCancelPending) return;
  const job = semanticJob;
  semanticCancelPending = true; renderSemanticJob(job);
  try {
    const result = await semanticApi(job,true);
    if (semanticJob?.job_id === result.job_id) semanticJob = result;
  } catch (error) { notify(error.message); }
  finally { semanticCancelPending = false; renderSemanticJob(semanticJob); }
});
document.addEventListener("visibilitychange",async () => {
  if (document.hidden || busy || !activeWorkspace) return;
  try {
    const status = await api("/api/status");
    if (status.workspace_id === activeWorkspace) updateSemanticStatus(status.semantic);
  } catch { /* Normal API actions surface connection failures. */ }
});
