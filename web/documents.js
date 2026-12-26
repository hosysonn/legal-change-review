/* Compact source browsing. Grouping uses document names, without loading NLP models. */
const DOCUMENT_TOPICS = [
  {id:"contracts",title:"Hợp đồng & nghỉ việc",icon:"file",hint:"Hợp đồng, chấm dứt và cơ cấu nhân sự",terms:/\b(hop dong|cham dut|thoi viec|co cau|su dung lao dong)\b/},
  {id:"pay",title:"Lương & bảo hiểm",icon:"shield",hint:"Lương, thanh toán, BHXH và nghỉ hưu",terms:/\b(luong|thuong|thanh toan|bao hiem|bhxh|nghi huu|huu tri|phuc loi)\b/},
  {id:"time",title:"Thời giờ & nghỉ phép",icon:"clock",hint:"Lịch nghỉ, làm thêm giờ và thai sản",terms:/\b(quoc khanh|nghi le|nghi phep|lam them|tang ca|thoi gio|thai san)\b/},
  {id:"training",title:"Đào tạo & thử việc",icon:"check",hint:"Tuyển dụng, học nghề và thử việc",terms:/\b(thu viec|dao tao|hoc nghe|tap nghe|tuyen dung|hoc phi)\b/},
  {id:"data",title:"Hồ sơ & dữ liệu",icon:"folder",hint:"Hồ sơ nhân sự, bảo mật và dữ liệu cá nhân",terms:/\b(ho so|du lieu|bao mat|rieng tu)\b/},
  {id:"general",title:"Nội quy & tổng hợp",icon:"grid",hint:"Nội quy chung và tài liệu chưa rõ chủ đề"}
];
const DOCUMENT_PAGE_SIZE = 5;
const documentViews = new Map();
let sourceDocuments = [], sourceWorkspace = "";
const normalizeDocumentName = value => String(value || "").toLocaleLowerCase("vi")
  .normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/đ/g,"d")
  .replace(/[^a-z0-9]+/g," ").trim();

function documentTopic(doc) {
  const text = normalizeDocumentName(documentTitle(doc) + " " + (doc.title || ""));
  // Specific pay/leave subjects win over generic references to a contract.
  return ["time","pay","training","data","contracts"]
    .map(id => DOCUMENT_TOPICS.find(topic => topic.id === id))
    .find(topic => topic.terms.test(text))?.id || "general";
}
function documentView() {
  if (!documentViews.has(sourceWorkspace)) documentViews.set(sourceWorkspace,{query:"",topic:"",page:1});
  return documentViews.get(sourceWorkspace);
}
function sourceFileLabel(doc) {
  if (/^synthetic[_ ]/i.test(doc.source_file || "")) return "Bộ tài liệu mô phỏng";
  return doc.source_file || "";
}
function updateSourceDocuments(status) {
  sourceWorkspace = status.workspace_id || activeWorkspace;
  sourceDocuments = status.source_documents || [];
  $("sourceSearch").value = documentView().query;
  renderDocumentTopics();
}
function syncDocumentControls() {
  $("sourceSearch").disabled = busy || !sourceDocuments.length;
  $("sourceClose").disabled = busy;
  $("sourceTopics").querySelectorAll("button").forEach(button => { button.disabled = busy; });
  const view = documentView();
  const pages = Number($("sourceNext").dataset.pages || 1);
  $("sourcePrevious").disabled = busy || view.page <= 1;
  $("sourceNext").disabled = busy || view.page >= pages;
}
function renderDocumentTopics() {
  const view = documentView();
  const query = normalizeDocumentName(view.query);
  const filtered = sourceDocuments.filter(doc => !query ||
    normalizeDocumentName([documentTitle(doc),doc.title,doc.source_file,doc.id].join(" ")).includes(query));
  const counts = new Map(DOCUMENT_TOPICS.map(topic => [topic.id,
    filtered.filter(doc => documentTopic(doc) === topic.id)]));
  const available = DOCUMENT_TOPICS.filter(topic => counts.get(topic.id).length);
  if (!query && view.topic && view.topic !== "all" && !counts.get(view.topic)?.length) {
    view.topic = ""; view.page = 1;
  }
  $("sourceCount").textContent = sourceDocuments.length + " tài liệu";
  $("sourceBrowser").hidden = !sourceDocuments.length;
  $("sourceEmpty").hidden = Boolean(sourceDocuments.length);
  $("sourceTopics").innerHTML = available.map(topic => {
    const docs = counts.get(topic.id), active = view.topic === topic.id;
    const passages = docs.reduce((sum,doc) => sum + Number(doc.passages || 0),0);
    return '<button type="button" class="document-topic' + (active ? " is-active" : "") +
      '" data-document-topic="' + topic.id + '" aria-pressed="' + active +
      '" aria-expanded="' + active + '" aria-controls="sourceDetails"><span class="document-topic-icon">' +
      icon(topic.icon) + '</span><span class="document-topic-count">' + docs.length +
      '</span><strong>' + esc(topic.title) + '</strong><small>' + formatNumber(passages) +
      ' đoạn · ' + esc(topic.hint) + '</small></button>';
  }).join("");
  $("sourceHint").textContent = query ?
    "Tìm thấy " + filtered.length + " / " + sourceDocuments.length + " tài liệu theo tên." :
    available.length + " chủ đề · Bấm một thẻ để mở danh sách. Nhóm gợi ý theo tên tài liệu.";
  $("sourceDetails").hidden = !view.topic;
  if (!view.topic) {
    $("sourceList").innerHTML = "";
    syncDocumentControls(); return;
  }
  const topic = DOCUMENT_TOPICS.find(item => item.id === view.topic);
  const matching = (view.topic === "all" ? filtered : counts.get(view.topic) || [])
    .slice().sort((a,b) => String(documentTitle(a)).localeCompare(String(documentTitle(b)),"vi") ||
      String(a.id).localeCompare(String(b.id)));
  const pages = Math.max(1,Math.ceil(matching.length / DOCUMENT_PAGE_SIZE));
  view.page = Math.max(1,Math.min(view.page,pages));
  const start = (view.page-1)*DOCUMENT_PAGE_SIZE;
  const shown = matching.slice(start,start+DOCUMENT_PAGE_SIZE);
  $("sourceDetailsTitle").textContent = topic?.title || "Kết quả tìm tài liệu";
  $("sourceDetailsSummary").textContent = matching.length ?
    "Đang xem " + (start+1) + "–" + (start+shown.length) + " / " + matching.length + " tài liệu." :
    "Không có tài liệu phù hợp. Thử tên khác hoặc xóa bộ lọc.";
  $("sourceList").innerHTML = shown.map(doc => '<article class="source-row" data-source-id="' +
    esc(doc.id) + '"><span class="document-icon">' + icon("file") + '</span><div class="source-copy"><h3>' +
    esc(documentTitle(doc)) + '</h3>' + (sourceFileLabel(doc) ? '<small>' + esc(sourceFileLabel(doc)) +
    '</small>' : "") + '<div class="source-meta"><span>' + formatNumber(doc.passages) +
    ' đoạn</span><span>Mã ' + esc(doc.id) + '</span>' +
    (doc.status === "draft" ? '<span class="source-status">Tài liệu dự thảo</span>' : "") +
    sourceLink(doc.source_url) + '</div></div></article>').join("");
  $("sourcePagination").hidden = matching.length <= DOCUMENT_PAGE_SIZE;
  $("sourcePageText").textContent = "Trang " + view.page + " / " + pages;
  $("sourceNext").dataset.pages = String(pages);
  syncDocumentControls();
}
function renderDocumentsWithMotion() {
  if (window.LegalMotion?.panelChange) window.LegalMotion.panelChange($("sourceBrowser"),renderDocumentTopics,{contentSelector:".source-topic-details"});
  else renderDocumentTopics();
}
document.getElementById("sourceTopics").addEventListener("click",event => {
  const button = event.target.closest("[data-document-topic]");
  if (!button || busy) return;
  const view = documentView();
  view.topic = view.topic === button.dataset.documentTopic ? "" : button.dataset.documentTopic;
  view.page = 1;
  renderDocumentsWithMotion();
});
document.getElementById("sourceSearch").addEventListener("input",event => {
  const view = documentView();
  view.query = event.target.value;
  view.topic = view.query.trim() ? "all" : "";
  view.page = 1;
  renderDocumentsWithMotion();
});
document.getElementById("sourceClose").addEventListener("click",() => {
  const view = documentView(), previous = view.topic;
  view.topic = ""; view.page = 1;
  renderDocumentsWithMotion();
  const target = $("sourceTopics").querySelector('[data-document-topic="' + previous + '"]');
  (target || $("sourceSearch")).focus({preventScroll:true});
});
for (const [id,direction] of [["sourcePrevious",-1],["sourceNext",1]]) {
  document.getElementById(id).addEventListener("click",() => {
    if (busy) return;
    documentView().page += direction;
    renderDocumentsWithMotion();
    $("sourceDetailsTitle").focus({preventScroll:true});
    if (window.LegalMotion?.scrollIntoView) window.LegalMotion.scrollIntoView($("sourceDetails"),{block:"nearest"});
    else $("sourceDetails").scrollIntoView({block:"nearest",behavior:"auto"});
  });
}

