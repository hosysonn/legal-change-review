const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl = value => { try { const u = new URL(value); return ["https:", "http:"].includes(u.protocol) ? u.href : ""; } catch { return ""; } };
const sourceLink = (url, title = "Văn bản nguồn ↗") => safeUrl(url) ? '<a href="' + esc(safeUrl(url)) + '" target="_blank" rel="noopener noreferrer">' + esc(title) + '</a>' : "";
const labels = {"1":"Có liên quan", "0":"Chưa thấy tín hiệu liên quan mạnh", "uncertain":"Cần xem xét thêm"};
let changes = [], currentRun = null, busy = false, historical = false;
let historyRows = [], activePage = "";
let selectedCategory = "", categoryPage = 1, lastFilteredCount = 0;
let resultViewMode = "grouped";
const openTopicGroups = new Set();
const CATEGORY_PAGE_SIZE = 10;
const CATEGORY_TITLES = {"1":"Liên quan", "uncertain":"Cần xem xét thêm", "0":"Ít tín hiệu liên quan"};
function escapeRegExp(value) { return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
function highlightText(text, terms) {
  const raw = String(text ?? "");
  const cleanTerms = [...new Set((terms || []).map(t => String(t || "").trim()).filter(t => t.length >= 2))]
    .sort((a, b) => b.length - a.length).slice(0, 24);
  if (!cleanTerms.length) return esc(raw);
  const pattern = new RegExp("(?<![\\p{L}\\p{N}])(" + cleanTerms.map(escapeRegExp).join("|") + ")(?![\\p{L}\\p{N}])", "giu");
  let out = "", last = 0, match;
  while ((match = pattern.exec(raw)) !== null) {
    out += esc(raw.slice(last, match.index)) + '<mark class="match-hl">' + esc(match[0]) + '</mark>';
    last = match.index + match[0].length;
    if (match[0].length === 0) pattern.lastIndex++;
  }
  return out + esc(raw.slice(last));
}
function categoryFor(item) {
  const label = String(item.weak_label ?? "");
  return label === "1" || label === "0" ? label : "uncertain";
}
let activeWorkspace = "", currentWorkspace = null, workspaceRows = [], canSearch = false;
const workspaceStates = new Map();
const pageNames = {overview:"Tổng quan", review:"Rà soát chính sách", documents:"Kho tài liệu", reports:"Báo cáo đã lưu", guide:"Hướng dẫn sử dụng"};
const pageScroll = {};
const draftNotes = new Map();
const icon = name => '<svg aria-hidden="true"><use href="#i-' + name + '"/></svg>';
const formatNumber = value => Number(value || 0).toLocaleString("vi-VN");
const documentTitle = doc => (doc.document_id || doc.id) === "PVN-DRAFT-2020" ? "Nội quy lao động PVN · Dự thảo 2020" : (changes.find(row => row.change_name === doc.title)?.display_name || doc.title || doc.document_id || doc.id);
function notify(message) {
  $("globalMessage").textContent = message;
  $("globalMessage").hidden = !message;
}
function showPage(name, focus = true, options = {}) {
  if (!Object.prototype.hasOwnProperty.call(pageNames, name)) {
    name = "overview";
    history.replaceState(null, "", "#overview");
  }
  const previousName = activePage;
  const previous = previousName ? $("page-" + previousName) : null;
  const next = $("page-" + name);
  const changed = previousName !== name;
  if (previousName && changed) pageScroll[previousName] = window.scrollY;
  const commit = () => {
    document.querySelectorAll(".page-view").forEach(page => { page.hidden = page !== next; });
    document.querySelectorAll(".nav-links [data-page]").forEach(link => {
      if (link.dataset.page === name) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    activePage = name;
    activeJourney = options.journey || ({documents:"documents",review:"review",reports:"report"}[name] || "");
    $("pageTitle").textContent = pageNames[name];
    document.title = pageNames[name] + " · Legal Review";
    updateJourney();
    const anchor = options.anchor && $(options.anchor);
    if (changed) {
      const top = anchor && !anchor.hidden ?
        Math.max(0,anchor.getBoundingClientRect().top + window.scrollY - Math.max(90,(innerHeight-anchor.offsetHeight)/2)) :
        pageScroll[name] || 0;
      window.scrollTo({left:0,top,behavior:"instant"});
    } else if (anchor && !anchor.hidden) {
      if (window.LegalMotion?.scrollIntoView) window.LegalMotion.scrollIntoView(anchor,{block:"center"});
      else anchor.scrollIntoView({block:"center",behavior:"auto"});
    }
    if (focus) (anchor || next.querySelector("h1"))?.focus({preventScroll:true});
  };
  if (changed && previous && window.LegalMotion?.transitionPage) {
    const order = ["overview","documents","review","reports","guide"];
    window.LegalMotion.transitionPage(previous,next,commit,order.indexOf(name) >= order.indexOf(previousName) ? 1 : -1);
  } else {
    commit();
    if (changed) window.LegalMotion?.enterPage(next);
    else window.LegalMotion?.updateIndicator();
  }
}
function navigate(name, options = {}) {
  if (!Object.prototype.hasOwnProperty.call(pageNames,name)) name = "overview";
  if (location.hash !== "#" + name) history.pushState(null,"","#" + name);
  showPage(name,true,options);
}
document.addEventListener("click", event => {
  const link = event.target.closest("[data-page]");
  if (!link) return;
  event.preventDefault();
  navigate(link.dataset.page);
});
window.addEventListener("hashchange", () => showPage(location.hash.slice(1)));
showPage(location.hash.slice(1) || "overview", false);


async function api(path, body) {
  if (!path.startsWith("/api/workspaces") && activeWorkspace) {
    if (body === undefined) path += (path.includes("?") ? "&" : "?") + "workspace_id=" + encodeURIComponent(activeWorkspace);
    else body = {workspace_id:activeWorkspace, ...body};
  }
  const response = await fetch(path, body === undefined ? {} : {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
  });
  let data;
  try { data = await response.json(); } catch { throw new Error("Máy chủ trả về phản hồi không hợp lệ."); }
  if (!response.ok) throw new Error(data.error || "Có lỗi xảy ra.");
  return data;
}

function syncControls() {
  const company = currentWorkspace?.kind === "company" && !currentWorkspace.archived;
  $("workspaceSelect").disabled = busy;
  $("createCompany").disabled = busy;
  $("companyName").disabled = busy;
  $("files").disabled = busy || !company;
  $("upload").disabled = $("ingest").disabled = busy || !company;
  $("search").disabled = $("batch").disabled = busy || !canSearch;
  document.querySelectorAll("[data-category]").forEach(button => { button.disabled = busy || !currentRun; });
  $("backCategories").disabled = busy;
  $("categoryPrevious").disabled = busy || categoryPage <= 1;
  $("categoryNext").disabled = busy || categoryPage * CATEGORY_PAGE_SIZE >= lastFilteredCount;
  syncChangeScope();
  syncDocumentControls();
  syncGuideControls();
  syncSemanticControls();
  ["change","query","topk","customQuery"].forEach(id => { $(id).disabled = busy; });
  updateJourney();
}
function renderWorkspaceCards() {
  $("workspaceCards").innerHTML = workspaceRows.map(row => {
    const active = row.id === activeWorkspace;
    return '<article class="workspace-card' + (active ? " is-active" : "") + (row.archived ? " is-archived" : "") +
      '"><strong>' + esc(row.name) + '</strong><p>' + (row.kind === "company" ? "Kho công ty" : "Dữ liệu minh họa") +
      ' · ' + formatNumber(row.documents) + ' đoạn' + (row.kind === "company" ? ' · ' + row.uploaded_files + ' tệp đã lưu' : "") +
      (row.archived ? ' · Đã lưu trữ' : "") + '</p><div class="actions">' +
      (active ? '<span class="current-workspace">● Đang sử dụng</span>' : !row.archived ?
        '<button class="button button-outline" data-ws-select="' + esc(row.id) + '">Chọn kho</button>' : "") +
      (row.kind === "company" ? '<button class="button button-outline" data-ws-archive="' + esc(row.id) +
        '" data-archived="' + (row.archived ? "false" : "true") + '">' + (row.archived ? "Khôi phục" : "Lưu trữ") + '</button>' : "") +
      '</div></article>';
  }).join("");
  $("workspaceCards").querySelectorAll("button").forEach(button => { button.disabled = busy; });
}
async function loadWorkspaces(preferred = "") {
  const data = await api("/api/workspaces");
  workspaceRows = data.workspaces;
  let stored = "";
  try { stored = localStorage.getItem("legalReviewWorkspace") || ""; } catch {}
  const available = id => workspaceRows.some(row => row.id === id && !row.archived);
  activeWorkspace = [preferred, activeWorkspace, stored, data.active_id].find(available) || data.active_id;
  currentWorkspace = workspaceRows.find(row => row.id === activeWorkspace);
  const options = kind => workspaceRows.filter(row => !row.archived && (kind === "company" ? row.kind === "company" : row.kind !== "company"))
    .map(row => '<option value="' + esc(row.id) + '">' + esc(row.name) + '</option>').join("");
  $("workspaceSelect").innerHTML = '<optgroup label="Kho công ty">' + options("company") +
    '</optgroup><optgroup label="Dữ liệu minh họa">' + options("sample") + '</optgroup>';
  $("workspaceSelect").value = activeWorkspace;
  try { localStorage.setItem("legalReviewWorkspace", activeWorkspace); } catch {}
  renderWorkspaceCards();
  syncControls();
}
function rememberWorkspace() {
  if (activeWorkspace) workspaceStates.set(activeWorkspace, {run:currentRun, historical, category:selectedCategory, page:categoryPage});
}
function emptyWorkspaceResults() {
  currentRun = null; historical = false; selectedCategory = ""; categoryPage = 1;
  $("resultCount").textContent = "0";
  $("resultCategories").hidden = $("categoryHint").hidden = $("categoryDetails").hidden = true;
  $("resultsPlaceholder").hidden = false;
  $("export").disabled = $("exportHtml").disabled = true;
  if ($("exportDocx")) $("exportDocx").disabled = true;
  if ($("exportActionHtml")) $("exportActionHtml").disabled = true;
  $("summary").textContent = "Kết quả sẽ chỉ tìm trong kho " + (currentWorkspace?.name || "đang chọn") + ".";
  $("results").innerHTML = "";
  $("reviewCoverage").hidden = true;
  updateJourney();
  $("resultsPlaceholder").innerHTML = '<span class="empty-illustration">' + icon("search") +
    '</span><strong>Sẵn sàng rà soát kho đang chọn</strong><p>Nạp tài liệu rồi chạy rà soát để xem 3 nhóm kết quả.</p>';
}
async function refreshWorkspace(preferred) {
  const old = activeWorkspace;
  await loadWorkspaces(preferred);
  if (old !== activeWorkspace) {
    $("files").value = ""; $("uploadStatus").textContent = "";
    intakeQueue = []; renderIntake();
    $("customQuery").value = ""; $("reportSearch").value = "";
    emptyWorkspaceResults();
    resetSemanticView();
  }
  await Promise.all([loadStatus(), loadHistory()]);
  if (old !== activeWorkspace) {
    const saved = workspaceStates.get(activeWorkspace);
    if (saved?.run) {
      currentRun = saved.run; historical = saved.historical;
      selectedCategory = saved.category || ""; categoryPage = saved.page || 1;
      renderRun();
    }
  }
}
async function switchWorkspace(id) {
  if (busy) { $("workspaceSelect").value = activeWorkspace; return; }
  rememberWorkspace(); busy = true; syncControls();
  try {
    await api("/api/workspaces/select", {workspace_id:id});
    await refreshWorkspace(id);
    notify("");
  } catch (error) { notify(error.message); }
  finally { busy = false; syncControls(); renderWorkspaceCards(); }
}
$("workspaceSelect").addEventListener("change", event => switchWorkspace(event.target.value));
$("companyForm").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  const name = $("companyName").value.trim();
  if (!name) return;
  rememberWorkspace(); busy = true; syncControls();
  try {
    const result = await api("/api/workspaces", {name});
    await refreshWorkspace(result.workspace.id);
    $("companyName").value = "";
    $("companyStatus").textContent = "Đã tạo kho " + result.workspace.name + ". Bạn có thể tải nội quy của công ty này ở bên dưới.";
    notify("");
  } catch (error) { $("companyStatus").textContent = error.message; }
  finally { busy = false; syncControls(); renderWorkspaceCards(); }
});
$("workspaceCards").addEventListener("click", async event => {
  const select = event.target.closest("[data-ws-select]");
  if (select) { await switchWorkspace(select.dataset.wsSelect); return; }
  const archive = event.target.closest("[data-ws-archive]");
  if (!archive || busy) return;
  rememberWorkspace(); busy = true; syncControls(); renderWorkspaceCards();
  try {
    const result = await api("/api/workspaces/archive", {workspace_id:archive.dataset.wsArchive, archived:archive.dataset.archived === "true"});
    await refreshWorkspace(result.active_id);
    $("companyStatus").textContent = result.workspace.archived ? "Đã lưu trữ kho. Tài liệu, nhãn và báo cáo vẫn được giữ; bấm Khôi phục để sử dụng lại." : "Đã khôi phục kho.";
  } catch (error) { $("companyStatus").textContent = error.message; }
  finally { busy = false; syncControls(); renderWorkspaceCards(); }
});

function lawDetails(change) {
  if (!change) return "";
  return '<details class="law-compare"><summary>Đọc điều khoản cũ và mới</summary>' +
    '<div><b>Cũ · ' + esc(change.old_locator) + '</b><p>' + esc(change.old_text) + '</p>' +
    sourceLink(change.old_source_url, "Nguồn điều khoản cũ ↗") + '</div>' +
    '<div><b>Mới · ' + esc(change.new_locator) + '</b><p>' + esc(change.new_text) + '</p>' +
    sourceLink(change.source_url, "Nguồn điều khoản mới ↗") + '</div></details>';
}

function showLaw() {
  const change = changes.find(row => row.id === $("change").value);
  if (!change) { $("law").textContent = "Chưa có dữ liệu thay đổi."; return; }
  $("law").innerHTML = "<b>" + esc(change.old_locator) + " → " + esc(change.new_locator) + "</b>" +
    '<div class="law-description">' + esc(change.change_query) + "</div>" +
    "<div>Áp dụng từ: " + esc(change.effective_date) + "</div>" +
    (change.current_law_title ? '<p class="field-hint">Căn cứ: ' + esc(change.current_law_title) +
      ' · kiểm tra nguồn ' + esc(change.checked_on) + '. Nội dung đối chiếu có thể là tóm tắt.</p>' : "") +
    lawDetails(change);
}

async function loadStatus() {
  const requestedWorkspace = activeWorkspace;
  const [status, rows] = await Promise.all([api("/api/status"), api("/api/changes")]);
  if (requestedWorkspace !== activeWorkspace) return;
  const selected = $("change").value;
  changes = rows;
  const mode = status.mode === "real" ? "Tài liệu của bạn" : status.mode === "public" ? "Nguồn công khai · dự thảo" : "Bộ mô phỏng";
  $("mode").textContent = mode;
  currentWorkspace = status.workspace;
  enterpriseStatus = status;
  canSearch = Boolean(rows.length && status.documents && (!status.intake ||
    (!status.intake.pending && (!status.intake.uploaded || status.intake.indexed)))) &&
    !status.catalog?.requires_refresh;
  $("uploadWorkspaceHint").textContent = currentWorkspace.kind === "company" ?
    "Tệp sẽ được lưu riêng vào " + currentWorkspace.name + "." : "Đây là kho minh họa. Hãy tạo hoặc chọn kho công ty để tải nội quy của bạn.";
  $("connectionDot").style.background = "#37b797";
  $("statDocs").textContent = formatNumber(status.documents);
  $("statSources").textContent = formatNumber(status.source_documents.length);
  $("statChanges").textContent = formatNumber(status.changes);
  $("statReviewed").textContent = formatNumber(status.user_reviewed);
  $("datasetNote").textContent = status.dataset_note;
  $("overviewScope").textContent = status.dataset_note;
  $("sourceCount").textContent = status.source_documents.length + " tài liệu";
  const counts = status.label_counts || {};
  const positive = Number(counts["1"] || 0), uncertain = Number(counts.uncertain || 0), negative = Number(counts["0"] || 0);
  const total = positive + uncertain + negative;
  const first = total ? positive / total * 100 : 0, second = total ? (positive + uncertain) / total * 100 : 0;
  $("labelDonut").style.setProperty("--label-gradient", total ? "conic-gradient(#31ab91 0% " + first + "%, #e6b257 " + first + "% " + second + "%, #b8c8ef " + second + "% 100%)" : "#e8edf5");
  $("labelDonut").setAttribute("aria-label", positive + " nhãn liên quan, " + uncertain + " chưa chắc, " + negative + " ít tín hiệu.");
  $("labelTotal").textContent = formatNumber(total);
  $("labelPositive").textContent = formatNumber(positive);
  $("labelUncertain").textContent = formatNumber(uncertain);
  $("labelNegative").textContent = formatNumber(negative);
  updateSourceDocuments(status);
  $("change").innerHTML = rows.map(row => '<option value="' + esc(row.id) + '">' + esc(row.display_name || row.change_name) + '</option>').join("");
  if (rows.some(row => row.id === selected)) $("change").value = selected;
  renderChangeScope();
  renderLawCatalog(status);
  renderGuideContext(status);
  updateSemanticStatus(status.semantic);
  renderIntake();
  syncControls();
  showLaw();
  loadAnalytics();
}

function renderDomainRiskSvg(domains) {
  const wrap = $("domainRiskSvg");
  if (!wrap) return;
  if (!domains || !domains.length) {
    wrap.innerHTML = '<p class="muted">Chưa có dữ liệu lĩnh vực trong kho này.</p>';
    return;
  }
  const maxVal = Math.max(1, ...domains.map(d => (d.relevant || 0) + (d.uncertain || 0)));
  const rowH = 32, padTop = 8, labelW = 216, barMaxW = 228, rightW = 84;
  const svgW = labelW + barMaxW + rightW;
  const svgH = padTop + domains.length * rowH + 30;
  const rowsSvg = domains.map((d, idx) => {
    const y = padTop + idx * rowH;
    const rel = Number(d.relevant || 0);
    const unc = Number(d.uncertain || 0);
    const relW = rel ? Math.max(6, Math.round((rel / maxVal) * barMaxW)) : 0;
    const uncW = unc ? Math.max(6, Math.round((unc / maxVal) * barMaxW)) : 0;
    const label = d.domain_label.length > 30 ? d.domain_label.slice(0, 29) + "…" : d.domain_label;
    return '<g transform="translate(0,' + y + ')">' +
      '<text x="' + (labelW - 12) + '" y="17" text-anchor="end" class="svg-label">' + esc(label) + '</text>' +
      '<rect x="' + labelW + '" y="6" width="' + barMaxW + '" height="14" rx="7" class="svg-track"/>' +
      (relW ? '<rect x="' + labelW + '" y="6" width="' + relW + '" height="14" rx="7" class="svg-bar-rel"/>' : '') +
      (uncW ? '<rect x="' + (labelW + relW + (relW ? 3 : 0)) + '" y="6" width="' + Math.max(0, Math.min(uncW, barMaxW - relW - (relW ? 3 : 0))) + '" height="14" rx="7" class="svg-bar-unc"/>' : '') +
      '<text x="' + (labelW + barMaxW + 10) + '" y="17" class="svg-val">' + rel + ' / ' + unc + '</text>' +
    '</g>';
  }).join("");
  const legendY = padTop + domains.length * rowH + 20;
  wrap.innerHTML =
    '<svg viewBox="0 0 ' + svgW + ' ' + svgH + '" class="svg-bar-chart" role="img" aria-label="Biểu đồ ảnh hưởng theo 8 lĩnh vực pháp luật">' +
      rowsSvg +
      '<g transform="translate(' + labelW + ',' + legendY + ')">' +
        '<rect x="0" y="-9" width="10" height="10" rx="3" class="svg-bar-rel"/>' +
        '<text x="15" y="0" class="svg-legend">Liên quan</text>' +
        '<rect x="86" y="-9" width="10" height="10" rx="3" class="svg-bar-unc"/>' +
        '<text x="101" y="0" class="svg-legend">Cần xem thêm (Liên quan / Xem thêm)</text>' +
      '</g>' +
    '</svg>';
}

function renderApprovalFunnelSvg(funnel, benchmark) {
  const wrap = $("approvalFunnelSvg");
  if (!wrap) return;
  const f = funnel || {};
  const stages = [
    {label: "Đoạn nội quy đã tách", value: Number(f.total_passages || 0), cls: "stage-1"},
    {label: "Cặp cần chú ý (Liên quan + Xem thêm)", value: Number(f.flagged_pairs || 0), cls: "stage-2"},
    {label: "Chuyên viên đã rà soát (Cấp 1)", value: Number(f.tier1_reviewed || 0), cls: "stage-3"},
    {label: "Pháp chế phê duyệt (Cấp 2)", value: Number(f.tier2_approved || 0), cls: "stage-4"},
  ];
  const maxVal = Math.max(1, ...stages.map(s => s.value));
  const svgW = 500, rowH = 44, barMaxW = 476;
  const svgH = stages.length * rowH + 10;
  const baseFlagged = Math.max(1, Number(f.flagged_pairs || 0));
  const rowsSvg = stages.map((s, idx) => {
    const y = 6 + idx * rowH;
    const w = s.value ? Math.max(18, Math.round((s.value / maxVal) * barMaxW)) : 8;
    const pct = idx >= 2 ? " (" + Math.round((s.value / baseFlagged) * 100) + "%)" : "";
    return '<g transform="translate(12,' + y + ')">' +
      '<text x="0" y="12" class="svg-label">' + esc(s.label) + '</text>' +
      '<text x="' + barMaxW + '" y="12" text-anchor="end" class="svg-val">' + formatNumber(s.value) + pct + '</text>' +
      '<rect x="0" y="18" width="' + barMaxW + '" height="14" rx="7" class="svg-track"/>' +
      '<rect x="0" y="18" width="' + w + '" height="14" rx="7" class="svg-funnel-' + (idx + 1) + '"/>' +
    '</g>';
  }).join("");
  wrap.innerHTML =
    '<svg viewBox="0 0 ' + svgW + ' ' + svgH + '" class="svg-bar-chart" role="img" aria-label="Biểu đồ phễu phê duyệt 2 cấp">' +
      rowsSvg +
    '</svg>';

  const benchBox = $("benchmarkMiniStrip");
  if (!benchBox) return;
  const md = benchmark?.datasets?.multi_domain_eval;
  const realPvn = benchmark?.datasets?.real_pvn_eval;
  if (!md || !md.summary) { benchBox.hidden = true; return; }
  const rows = md.summary.filter(r => r.query_type === "change");
  if (!rows.length) { benchBox.hidden = true; return; }
  benchBox.hidden = false;
  const k = md.k || 5;
  const realTop = realPvn?.summary?.filter(r => r.query_type === "change").slice(-1)[0];
  benchBox.innerHTML =
    '<p class="catalog-subhead">Thực nghiệm ' + rows.length + ' phương pháp (8 lĩnh vực · ' + md.changes + ' truy vấn · k=' + k + ')</p>' +
    '<table class="bench-mini-table"><thead><tr><th>Phương pháp</th><th>Recall@' + k + '</th><th>MRR@' + k + '</th><th>nDCG@' + k + '</th></tr></thead><tbody>' +
    rows.map(r =>
      '<tr><td>' + esc(r.method_label) + '</td><td><strong>' + Number(r["Recall@" + k]).toFixed(3) + '</strong></td>' +
      '<td>' + Number(r["MRR@" + k]).toFixed(3) + '</td><td>' + Number(r["nDCG@" + k]).toFixed(3) + '</td></tr>'
    ).join("") + '</tbody></table>' +
    (realTop ? '<p class="muted" style="margin:8px 0 0;font-size:12px">Trên 167 đoạn tài liệu thật PVN (0% mô phỏng): <strong>' + esc(realTop.method_label) + '</strong> đạt Recall@' + k + ' = <strong>' + Number(realTop["Recall@" + k]).toFixed(3) + '</strong> · MRR@' + k + ' = <strong>' + Number(realTop["MRR@" + k]).toFixed(3) + '</strong>.</p>' : '');
}

async function loadAnalytics() {
  const requested = activeWorkspace;
  try {
    const data = await api("/api/analytics");
    if (requested !== activeWorkspace) return;
    renderDomainRiskSvg(data.domains);
    renderApprovalFunnelSvg(data.funnel, data.benchmark);
  } catch {
    // Non-critical dashboard card
  }
}

function localTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("vi-VN");
}

function reportRow(run, compact = false) {
  const dataset = run.workspace_name || (run.dataset === "public_hr_corpus" ? "PVN · Kho minh họa" : run.dataset === "real_hr" ? "Kho nội bộ trước đây" : run.dataset);
  return '<article class="report-row"><span class="report-icon">' + icon("file") + '</span><div class="report-row-main"><button class="history-open" data-run="' +
    esc(run.id) + '">' + esc(run.title) + '</button><p>' + esc(localTime(run.created_at)) + ' · ' + esc(dataset) + ' · #' + esc(run.id.slice(0,8)) +
    '</p></div>' + (compact ? '<button class="text-button" data-run="' + esc(run.id) + '">Mở ↗</button>' :
      '<div class="report-downloads"><a href="/api/reviews/' + esc(run.id) + '/docx?only_relevant=1&workspace_id=' + encodeURIComponent(run.workspace_id || run.dataset) + '" aria-label="Tải Word đề xuất sửa: ' + esc(run.title) + '">Word ↓</a>' +
      '<a href="/api/reviews/' + esc(run.id) + '/html?only_relevant=1&workspace_id=' + encodeURIComponent(run.workspace_id || run.dataset) + '" aria-label="Tải danh sách cần sửa: ' + esc(run.title) + '">Việc cần sửa ↓</a>' +
      '<a href="/api/reviews/' + esc(run.id) + '/csv?workspace_id=' + encodeURIComponent(run.workspace_id || run.dataset) + '" aria-label="Tải CSV: ' + esc(run.title) + '">CSV ↓</a>' +
      '<a href="/api/reviews/' + esc(run.id) + '/html?workspace_id=' + encodeURIComponent(run.workspace_id || run.dataset) + '" aria-label="Tải HTML: ' + esc(run.title) + '">HTML ↓</a></div>') + '</article>';
}
function renderCompareSelectors() {
  const baseSel = $("compareBaseSelect"), targetSel = $("compareTargetSelect"), btn = $("compareRunsBtn");
  if (!baseSel || !targetSel || !btn) return;
  if (historyRows.length < 2) {
    baseSel.innerHTML = '<option value="">Cần ít nhất 2 báo cáo đã lưu…</option>';
    targetSel.innerHTML = '<option value="">Cần ít nhất 2 báo cáo đã lưu…</option>';
    baseSel.disabled = targetSel.disabled = btn.disabled = true;
    return;
  }
  const prevBase = baseSel.value, prevTarget = targetSel.value;
  const opts = historyRows.map(r => '<option value="' + esc(r.id) + '">' + esc(r.title) + ' · ' + esc(localTime(r.created_at)) + '</option>').join("");
  baseSel.innerHTML = opts;
  targetSel.innerHTML = opts;
  baseSel.disabled = targetSel.disabled = btn.disabled = false;
  targetSel.value = historyRows.some(r => r.id === prevTarget) ? prevTarget : historyRows[0].id;
  baseSel.value = historyRows.some(r => r.id === prevBase) ? prevBase : historyRows[1].id;
}
function renderHistory() {
  const query = $("reportSearch").value.trim().toLocaleLowerCase("vi");
  const filtered = historyRows.filter(row => [row.title,row.workspace_name,row.dataset,localTime(row.created_at),row.id].join(" ").toLocaleLowerCase("vi").includes(query));
  $("reportCount").textContent = filtered.length;
  $("history").innerHTML = filtered.length ? filtered.map(run => reportRow(run)).join("") :
    '<div class="empty-state"><span class="empty-illustration">' + icon("file") + '</span><strong>' +
    (query ? "Không tìm thấy báo cáo phù hợp" : "Chưa có báo cáo đã lưu") +
    '</strong><p>' + (query ? "Thử tên, ngày hoặc mã báo cáo khác." : "Chạy một lượt rà soát để tạo báo cáo đầu tiên.") + '</p></div>';
  $("recentReports").innerHTML = historyRows.length ? historyRows.slice(0,3).map(run => reportRow(run,true)).join("") :
    '<p class="muted">Chưa có lượt rà soát. Bắt đầu từ màn hình Rà soát chính sách.</p>';
  renderCompareSelectors();
}
async function loadHistory() {
  const requestedWorkspace = activeWorkspace;
  const rows = await api("/api/reviews");
  if (requestedWorkspace !== activeWorkspace) return;
  historyRows = rows;
  renderHistory();
}
$("reportSearch").addEventListener("input", renderHistory);

function resultHtml(item, groupIndex, group) {
  const isUser = item.label_source === "USER_REVIEW";
  const semantic = item.score_method === "RRF";
  const label = labels[item.weak_label] || "Chưa có nhãn";
  const confidence = item.weak_confidence ? '<span class="ai-confidence">Mức gợi ý ' +
    Math.round(Number(item.weak_confidence) * 100) + '%</span>' : "";
  const hintClass = categoryFor(item) === "1" ? " is-positive" : categoryFor(item) === "uncertain" ? " is-uncertain" : "";
  const isApproved = isUser && item.label_status === "legal_approved";
  const statusRole = isApproved ? "Pháp chế phê duyệt" : isUser ? "Chuyên viên rà soát" : "Hệ thống gợi ý";
  const roleBadge = isApproved ? '<span class="role-pill is-approved">Phê duyệt cấp 2</span>' :
    isUser ? '<span class="role-pill is-reviewed">Đã rà soát</span>' : "";
  const hint = '<div class="ai-hint' + hintClass + (isApproved ? ' is-legal-approved' : '') + '"><span class="ai-dot"></span><strong>' +
    (item.weak_label ? statusRole + ": " : "Cần xem: ") + esc(label) + '</strong>' + roleBadge + confidence + '</div>';
  const evidence = '<details class="result-tools"><summary>Từ khớp và lý do gợi ý</summary><div class="matching-terms">' +
    (item.matched_terms || []).map(term => '<span>' + esc(term) + '</span>').join(" ") + '</div>' +
    '<p class="evidence-copy">' + esc(item.weak_reason || (semantic ? "Kết quả kết hợp thứ hạng từ khóa và ngữ nghĩa." : "Kết quả xếp hạng dựa trên từ xuất hiện trong truy vấn và đoạn văn.")) +
    '<small>' + (isUser ? "Người dùng tự xem; chưa qua rà soát độc lập." : semantic ? "BM25 + BGE-M3; điểm RRF và cosine không phải xác suất hoặc kết luận pháp lý." : "Luật từ khóa + BM25; mức gợi ý chưa được hiệu chuẩn thành xác suất.") +
    '</small></p>' + (semantic ? '<span class="semantic-score-evidence">BM25 ' + esc(item.bm25_score) + ' · Cosine ' + esc(item.dense_score) + '</span>' : "") + '</details>';
  const editable = currentRun.mode !== "demo" && group.change && group.query_type !== "custom";
  const noteKey = currentRun.id + ":" + groupIndex + ":" + item.id;
  const decision = editable ? '<details class="decision"' + (isUser ? ' open' : '') + '><summary>Đánh dấu kết quả & thêm ghi chú</summary><label>Ghi chú rà soát (tùy chọn)<textarea class="review-note" rows="2" maxlength="1000" placeholder="Ghi lý do hoặc việc cần sửa">' +
    esc(draftNotes.get(noteKey) ?? (isUser ? item.weak_reason : "")) + '</textarea></label><div class="actions">' +
    ["1","0","uncertain"].map(value => '<button class="button ' +
      (isUser && item.weak_label === value ? "button-primary" : "button-outline") + '" data-label="' + value +
      '" data-passage="' + esc(item.id) + '" data-group="' + groupIndex + '">' + esc(labels[value]) + '</button>').join("") +
    '<span class="label-feedback" role="status"></span></div></details>' : "";
  const diffIcon = '<svg class="btn-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5H5v14h4M15 5h4v14h-4M12 3v18"/></svg>';
  const copyIcon = '<svg class="btn-ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
  const diffBtn = group.change ? '<button type="button" class="quick-btn diff-btn" data-analyze-diff="' + esc(item.id) + '" data-group="' + groupIndex + '">' + diffIcon + '<span>Đối chiếu khác biệt</span></button>' : "";
  const copyBtn = '<button type="button" class="quick-btn copy-btn" data-copy-summary="' + esc(item.id) + '" data-group="' + groupIndex + '" title="Sao chép tóm tắt để gửi Word / Email / Zalo">' + copyIcon + '<span>Sao chép</span></button>';
  const quickActions = editable ? '<div class="actions quick-actions" aria-label="Duyệt nhanh">' +
    diffBtn + copyBtn +
    '<button type="button" class="quick-btn ' + (isUser && item.weak_label === "1" ? "is-selected-pos" : "") + '" data-label="1" data-passage="' + esc(item.id) + '" data-group="' + groupIndex + '">Liên quan</button>' +
    '<button type="button" class="quick-btn ' + (isUser && item.weak_label === "uncertain" ? "is-selected-unc" : "") + '" data-label="uncertain" data-passage="' + esc(item.id) + '" data-group="' + groupIndex + '">Xem thêm</button>' +
    '<button type="button" class="quick-btn ' + (isUser && item.weak_label === "0" ? "is-selected-neg" : "") + '" data-label="0" data-passage="' + esc(item.id) + '" data-group="' + groupIndex + '">Bỏ qua</button>' +
    '<span class="label-feedback" role="status"></span></div>' : '<div class="actions quick-actions">' + diffBtn + copyBtn + '</div>';
  const long = item.text.length > 420;
  return '<article class="result" data-result-group="' + groupIndex + '" data-item="' + esc(item.id) + '"><div class="result-top"><span class="rank">' + item.rank +
    '</span><div class="result-heading"><h3>' + esc(documentTitle(item)) + '</h3><div class="meta">' +
    esc(item.section) + " · " + esc(item.id) +
    (item.source_document_status === "draft" ? ' <span class="source-status">Tài liệu dự thảo</span>' : "") +
    " " + sourceLink(item.source_url, "Nguồn ↗") + '</div></div><span class="score">' + esc(item.score_method || "BM25") + ' ' + esc(item.score) + '</span></div>' +
    '<p class="result-text' + (long ? ' text-collapsed' : '') + '">' + highlightText(item.text, item.matched_terms) + '</p>' +
    (long ? '<button class="text-button expand-text" data-expand aria-expanded="false">Đọc toàn bộ đoạn ↓</button>' : "") +
    '<div class="result-hint-row">' + hint + quickActions + '</div><div class="diff-box" hidden></div>' + evidence + decision + '</article>';
}

function renderRun() {
  if (!currentRun) return;
  const entries = currentRun.groups.flatMap((group,groupIndex) => group.results.map(item => ({item,group,groupIndex})));
  const counts = {"1":0,"uncertain":0,"0":0};
  entries.forEach(entry => counts[categoryFor(entry.item)]++);
  if (!Object.prototype.hasOwnProperty.call(CATEGORY_TITLES,selectedCategory)) selectedCategory = "";
  $("resultCategories").hidden = false;
  $("resultsPlaceholder").hidden = true;
  document.querySelectorAll("[data-category]").forEach(button => {
    const active = button.dataset.category === selectedCategory;
    button.setAttribute("aria-pressed",String(active));
    button.setAttribute("aria-expanded",String(active));
    button.classList.toggle("is-active",active);
    button.querySelector("[data-category-count]").textContent = formatNumber(counts[button.dataset.category]);
  });
  $("resultCount").textContent = formatNumber(entries.length);
  const unmatched = currentRun.groups.filter(group => !group.results.length);
  const unique = new Set(entries.map(entry => entry.item.id)).size;
  $("reviewCoverage").hidden = false;
  $("reviewCoverage").textContent = unique + " đoạn khác nhau trong các kết quả được trả về. " +
    (unmatched.length ? unmatched.length + " truy vấn chưa tìm thấy kết quả: " +
      unmatched.map(group => group.change?.display_name || group.change?.id || "Truy vấn riêng").join("; ") +
      ". Không có kết quả không có nghĩa là đã tuân thủ." :
      "Mỗi đoạn có thể xuất hiện dưới nhiều thay đổi. Nhãn liên quan chưa phải kết luận vi phạm.");
  $("summary").textContent = entries.length + " kết quả · " + currentRun.groups.length + " truy vấn · " +
    (currentRun.method || "BM25") + " · " + localTime(currentRun.created_at) + (historical ? " · Bản lưu chỉ đọc" : " · Đã lưu tự động") +
    " · " + (currentRun.workspace_name || currentWorkspace?.name || "");
  $("export").disabled = $("exportHtml").disabled = false;
  if ($("exportDocx")) $("exportDocx").disabled = false;
  if ($("exportActionHtml")) $("exportActionHtml").disabled = counts["1"] === 0;
  const impactBox = $("docImpactBox");
  if (impactBox) {
    const byDoc = new Map();
    entries.forEach(entry => {
      const title = documentTitle(entry.item);
      if (!byDoc.has(title)) byDoc.set(title, {title, pos: new Set(), unc: new Set()});
      const rec = byDoc.get(title);
      const topic = entry.group.change?.display_name || entry.group.change?.change_name || "Truy vấn riêng";
      const cat = categoryFor(entry.item);
      if (cat === "1") rec.pos.add(topic);
      else if (cat === "uncertain") rec.unc.add(topic);
    });
    const rows = [...byDoc.values()].sort((a, b) => (b.pos.size - a.pos.size) || (b.unc.size - a.unc.size) || a.title.localeCompare(b.title, "vi"));
    impactBox.hidden = !rows.length;
    if (rows.length) {
      $("docImpactCount").textContent = rows.length + " tệp";
      $("docImpactTable").innerHTML = '<table class="doc-impact-table"><thead><tr><th>Tài liệu nội bộ</th><th>Liên quan</th><th>Cần xem</th><th>Quy định liên quan chính</th></tr></thead><tbody>' +
        rows.map(r => '<tr><td><button type="button" class="text-button" data-impact-doc="' + esc(r.title) + '">' + esc(r.title) + '</button></td>' +
          '<td><span class="impact-badge pos">' + r.pos.size + '</span></td>' +
          '<td><span class="impact-badge unc">' + r.unc.size + '</span></td>' +
          '<td class="impact-topics">' + (r.pos.size ? esc([...r.pos].slice(0, 4).join(" · ")) + (r.pos.size > 4 ? " (+" + (r.pos.size - 4) + ")" : "") : '<span class="muted">—</span>') + '</td></tr>').join("") +
        '</tbody></table>';
    }
  }
  $("categoryDetails").hidden = !selectedCategory;
  $("categoryHint").hidden = Boolean(selectedCategory);
  $("categoryHint").textContent = entries.length ? "Chọn một nhóm ở trên để xem nội dung. Số đếm là các kết quả theo từng thay đổi." :
    "Chưa tìm thấy kết quả phù hợp. Thử một truy vấn khác.";
  if (!selectedCategory) {
    lastFilteredCount = 0;
    $("results").innerHTML = "";
    syncControls();
    return;
  }
  const reviewedCount = entries.filter(e => e.item.label_source === "USER_REVIEW").length;
  const approvedCount = entries.filter(e => e.item.label_source === "USER_REVIEW" && e.item.label_status === "legal_approved").length;
  const pct = entries.length ? Math.round((reviewedCount / entries.length) * 100) : 0;
  const progressStrip = $("reviewProgressStrip");
  if (progressStrip) {
    progressStrip.hidden = !entries.length;
    $("reviewProgressLabel").textContent = "Tiến độ rà soát: " + formatNumber(reviewedCount) + " / " + formatNumber(entries.length) + " kết quả";
    $("reviewProgressPct").textContent = pct + "%";
    $("reviewProgressFill").style.width = pct + "%";
    const appBadge = $("reviewApprovedBadge");
    if (appBadge) {
      appBadge.hidden = approvedCount === 0;
      appBadge.textContent = "Pháp chế duyệt: " + formatNumber(approvedCount);
    }
  }
  const categoryEntries = entries.filter(entry => categoryFor(entry.item) === selectedCategory);
  const fc = $("filterChange"), fd = $("filterDoc"), fs = $("filterStatus"), ft = $("filterText");
  if (fc && fd) {
    const prevC = fc.value, prevD = fd.value;
    const changeOpts = [...new Map(categoryEntries.map(e => [e.group.change?.id || "custom", e.group.change?.display_name || e.group.change?.change_name || "Truy vấn riêng"])).entries()];
    fc.innerHTML = '<option value="">Tất cả chủ đề (' + changeOpts.length + ')</option>' +
      changeOpts.map(([id, name]) => '<option value="' + esc(id) + '">' + esc(name) + '</option>').join("");
    fc.value = changeOpts.some(([id]) => id === prevC) ? prevC : "";
    const docOpts = [...new Set(categoryEntries.map(e => documentTitle(e.item)))].sort((a, b) => a.localeCompare(b, "vi"));
    fd.innerHTML = '<option value="">Tất cả tài liệu (' + docOpts.length + ')</option>' +
      docOpts.map(name => '<option value="' + esc(name) + '">' + esc(name) + '</option>').join("");
    fd.value = docOpts.includes(prevD) ? prevD : "";
  }
  const fChange = fc?.value || "", fDoc = fd?.value || "", fStatus = fs?.value || "";
  const chipsWrap = $("quickStatusChips");
  if (chipsWrap) {
    const cAll = categoryEntries.length;
    const cRev = categoryEntries.filter(e => e.item.label_source === "USER_REVIEW").length;
    const cPend = cAll - cRev;
    const cApp = categoryEntries.filter(e => e.item.label_source === "USER_REVIEW" && e.item.label_status === "legal_approved").length;
    const chipDefs = [
      ["", "Tất cả", cAll],
      ["pending", "Chưa rà soát", cPend],
      ["reviewed", "Đã rà soát", cRev],
      ["approved", "Pháp chế duyệt", cApp],
    ];
    chipsWrap.innerHTML = chipDefs.map(([val, lbl, cnt]) =>
      '<button type="button" class="status-chip' + (fStatus === val ? ' is-active' : '') + '" data-status-chip="' + val + '" aria-pressed="' + String(fStatus === val) + '">' +
      esc(lbl) + ' <span>' + formatNumber(cnt) + '</span></button>'
    ).join("");
  }
  const fText = (ft?.value || "").trim().toLocaleLowerCase("vi");
  const matching = categoryEntries.filter(entry => {
    if (fChange && (entry.group.change?.id || "custom") !== fChange) return false;
    if (fDoc && documentTitle(entry.item) !== fDoc) return false;
    const isRev = entry.item.label_source === "USER_REVIEW";
    const isApp = isRev && entry.item.label_status === "legal_approved";
    if (fStatus === "reviewed" && !isRev) return false;
    if (fStatus === "pending" && isRev) return false;
    if (fStatus === "approved" && !isApp) return false;
    if (fText && !(entry.item.text + " " + entry.item.section + " " + documentTitle(entry.item)).toLocaleLowerCase("vi").includes(fText)) return false;
    return true;
  });
  lastFilteredCount = matching.length;
  $("categoryTitle").textContent = CATEGORY_TITLES[selectedCategory];
  const toggleAllBtn = $("toggleAllGroups");
  document.querySelectorAll("[data-result-view]").forEach(btn => {
    const active = btn.dataset.resultView === resultViewMode;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-pressed", String(active));
  });
  if (resultViewMode === "grouped") {
    const allGroups = new Map();
    matching.forEach(entry => {
      if (!allGroups.has(entry.groupIndex)) allGroups.set(entry.groupIndex, {group: entry.group, items: []});
      allGroups.get(entry.groupIndex).items.push(entry.item);
    });
    if (allGroups.size && !openTopicGroups.size) {
      openTopicGroups.add(allGroups.keys().next().value);
    }
    $("categorySummary").textContent = matching.length ?
      allGroups.size + " chủ đề · " + matching.length + " đoạn" +
      (matching.length < categoryEntries.length ? " (đã lọc từ " + categoryEntries.length + ")" : "") +
      " — bấm từng chủ đề để mở xem." :
      (categoryEntries.length ? "Không có kết quả khớp bộ lọc hiện tại." : "Nhóm này chưa có kết quả.");
    if (toggleAllBtn) {
      toggleAllBtn.hidden = allGroups.size <= 1;
      const allOpen = allGroups.size > 0 && [...allGroups.keys()].every(k => openTopicGroups.has(k));
      toggleAllBtn.textContent = allOpen ? "Thu gọn tất cả" : "Mở tất cả";
    }
    $("results").innerHTML = matching.length ? [...allGroups.entries()].map(([index, entry]) => {
      const change = entry.group.change;
      const title = change?.display_name || change?.change_name || "Truy vấn riêng";
      const rev = entry.items.filter(it => it.label_source === "USER_REVIEW").length;
      const docNames = [...new Set(entry.items.map(documentTitle))];
      const isOpen = openTopicGroups.has(index);
      return '<details class="topic-group-card" data-topic-group="' + index + '"' + (isOpen ? ' open' : '') + '>' +
        '<summary class="topic-group-summary">' +
          '<span class="group-index">' + String(index + 1).padStart(2, "0") + '</span>' +
          '<span class="topic-group-main"><strong>' + esc(title) + '</strong>' +
            '<small>' + esc(docNames.slice(0, 2).join(" · ")) + (docNames.length > 2 ? " (+" + (docNames.length - 2) + " tệp)" : "") + '</small></span>' +
          '<span class="topic-group-badges">' +
            '<span class="count-pill">' + entry.items.length + ' đoạn</span>' +
            (rev ? '<span class="impact-badge pos">Đã duyệt ' + rev + '/' + entry.items.length + '</span>' : '') +
          '</span>' +
        '</summary>' +
        '<div class="topic-group-body">' +
          '<div class="topic-group-law"><div class="topic-law-head"><p>' + esc(entry.group.query) + '</p>' +
            (change && entry.items.length > 1 ? '<button type="button" class="button button-outline button-small" data-analyze-topic="' + index + '">Đối chiếu tất cả (' + entry.items.length + ' đoạn)</button>' : '') +
          '</div>' + lawDetails(change) + '</div>' +
          entry.items.map(item => resultHtml(item, index, entry.group)).join("") +
        '</div></details>';
    }).join("") : '<div class="category-empty"><span>' + icon("check") +
      '</span><strong>Chưa có kết quả phù hợp</strong><p>Thử đổi bộ lọc hoặc chọn một nhóm khác ở trên.</p></div>';
    $("categoryPagination").hidden = true;
  } else {
    if (toggleAllBtn) toggleAllBtn.hidden = true;
    const pages = Math.max(1,Math.ceil(matching.length/CATEGORY_PAGE_SIZE));
    categoryPage = Math.max(1,Math.min(categoryPage,pages));
    const start = (categoryPage-1)*CATEGORY_PAGE_SIZE;
    const pageEntries = matching.slice(start,start+CATEGORY_PAGE_SIZE);
    const groups = new Map();
    pageEntries.forEach(entry => {
      if (!groups.has(entry.groupIndex)) groups.set(entry.groupIndex,{group:entry.group,items:[]});
      groups.get(entry.groupIndex).items.push(entry.item);
    });
    $("categorySummary").textContent = matching.length ? "Đang xem " + (start+1) + "–" + (start+pageEntries.length) +
      " / " + matching.length + (matching.length < categoryEntries.length ? " kết quả đã lọc (trong " + categoryEntries.length + ")" : " kết quả trong nhóm.") :
      (categoryEntries.length ? "Không có kết quả khớp bộ lọc hiện tại." : "Nhóm này chưa có kết quả.");
    $("results").innerHTML = pageEntries.length ? [...groups.entries()].map(([index,entry]) => {
      const change = entry.group.change;
      const header = currentRun.groups.length > 1 ? '<div class="batch-heading"><span class="group-index">' +
        String(index+1).padStart(2,"0") + '</span><div><h3>' +
        esc(change?.display_name || change?.change_name || "Truy vấn riêng") + '</h3><p>' +
        esc(entry.group.query) + '</p>' + lawDetails(change) + '</div></div>' : "";
      return '<section class="review-group">' + header +
        entry.items.map(item => resultHtml(item,index,entry.group)).join("") + '</section>';
    }).join("") : '<div class="category-empty"><span>' + icon("check") +
      '</span><strong>Chưa có kết quả trong nhóm này</strong><p>Bạn có thể chọn một nhóm khác ở trên.</p></div>';
    $("categoryPagination").hidden = matching.length <= CATEGORY_PAGE_SIZE;
    $("categoryPageText").textContent = "Trang " + categoryPage + " / " + pages;
  }
  syncControls();
  window.LegalMotion?.resultsChanged();
}
function renderRunWithMotion() {
  if (window.LegalMotion?.panelChange) window.LegalMotion.panelChange($("categoryDetails").parentElement,renderRun);
  else renderRun();
}
function selectCategory(category) {
  if (!currentRun || busy) return;
  selectedCategory = selectedCategory === category ? "" : category;
  categoryPage = 1;
  openTopicGroups.clear();
  renderRunWithMotion();
}
$("resultCategories").addEventListener("click",event => {
  const button = event.target.closest("[data-category]");
  if (button) selectCategory(button.dataset.category);
});
$("backCategories").addEventListener("click",() => {
  const previous = selectedCategory;
  selectedCategory = ""; categoryPage = 1; renderRunWithMotion();
  document.querySelector('[data-category="' + previous + '"]')?.focus({preventScroll:true});
});
function changeCategoryPage(direction) {
  if (busy || !selectedCategory) return;
  categoryPage += direction;
  renderRunWithMotion();
  $("categoryTitle").focus({preventScroll:true});
  if (window.LegalMotion?.scrollIntoView) window.LegalMotion.scrollIntoView($("categoryDetails"),{block:"nearest"});
  else $("categoryDetails").scrollIntoView({block:"nearest",behavior:"auto"});
}
$("categoryPrevious").addEventListener("click",() => changeCategoryPage(-1));
$("categoryNext").addEventListener("click",() => changeCategoryPage(1));
["filterChange","filterDoc","filterStatus"].forEach(id => {
  $(id)?.addEventListener("change", () => { categoryPage = 1; renderRun(); });
});
$("filterText")?.addEventListener("input", () => { categoryPage = 1; renderRun(); });
document.addEventListener("click", event => {
  const modeBtn = event.target.closest("[data-result-view]");
  if (modeBtn) {
    resultViewMode = modeBtn.dataset.resultView;
    categoryPage = 1;
    renderRun();
    return;
  }
  if (event.target.closest("#toggleAllGroups")) {
    const cards = [...document.querySelectorAll("#results details.topic-group-card")];
    const allOpen = cards.length > 0 && cards.every(c => c.open);
    cards.forEach(c => {
      const idx = Number(c.dataset.topicGroup);
      c.open = !allOpen;
      if (c.open) openTopicGroups.add(idx);
      else openTopicGroups.delete(idx);
    });
    $("toggleAllGroups").textContent = allOpen ? "Mở tất cả" : "Thu gọn tất cả";
  }
});
$("results").addEventListener("toggle", event => {
  const card = event.target;
  if (!card.matches("details.topic-group-card")) return;
  const idx = Number(card.dataset.topicGroup);
  if (card.open) openTopicGroups.add(idx);
  else openTopicGroups.delete(idx);
  const cards = [...document.querySelectorAll("#results details.topic-group-card")];
  if ($("toggleAllGroups") && cards.length) {
    $("toggleAllGroups").textContent = cards.every(c => c.open) ? "Thu gọn tất cả" : "Mở tất cả";
  }
}, true);

async function acceptReviewRun(run) {
  currentRun = run;
  historical = false;
  const allItems = run.groups.flatMap(g => g.results || []);
  const hasPos = allItems.some(item => categoryFor(item) === "1");
  const hasUnc = allItems.some(item => categoryFor(item) === "uncertain");
  selectedCategory = hasPos ? "1" : hasUnc ? "uncertain" : (allItems.length ? "0" : "");
  categoryPage = 1;
  renderRun();
  window.LegalMotion?.categoriesChanged();
  requestAnimationFrame(() => window.LegalMotion?.scrollIntoView ?
    window.LegalMotion.scrollIntoView($("resultCategories"),{block:"nearest"}) :
    $("resultCategories").scrollIntoView({block:"nearest",behavior:"auto"}));
  await loadHistory();
}

async function runSearch(batch = false) {
  if (busy || !canSearch) return;
  if (batch && $("reviewScope").value === "selected" &&
      !$("changeChecklist").querySelector("input:checked")) {
    notify("Hãy chọn ít nhất một thay đổi pháp luật."); return;
  }
  busy = true;
  syncControls();
  $("search").disabled = $("batch").disabled = true;
  $("results").setAttribute("aria-busy", "true");
  notify("");
  $("summary").textContent = batch ? "Đang đối chiếu các thay đổi trong phạm vi đã chọn và lưu báo cáo…" : "Đang tìm và lưu kết quả…";
  try {
    const body = {change_id:$("change").value, query_type:$("query").value, top_k:$("topk").value, method:$("retrievalMethod").value};
    if (!batch) body.query = $("customQuery").value.trim();
    else if ($("reviewScope").value === "selected") {
      body.change_ids = [...$("changeChecklist").querySelectorAll("input:checked")].map(input => input.value);
    }
    const data = await api(batch ? "/api/review" : "/api/search", body);
    const run = data.job_id ? await watchSemanticJob(data) : (batch ? data : data.run);
    await acceptReviewRun(run);
  } catch (error) {
    $("summary").textContent = "Không hoàn tất: " + error.message;
    notify(error.message);
  } finally {
    busy = false;
    syncControls();
    $("results").setAttribute("aria-busy", "false");
  }
}

$("change").addEventListener("change", showLaw);
$("search").addEventListener("click", () => runSearch());
$("batch").addEventListener("click", () => runSearch(true));
$("customQuery").addEventListener("keydown", event => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) runSearch();
});
$("results").addEventListener("input", event => {
  if (!event.target.matches(".review-note") || !currentRun) return;
  const article = event.target.closest("article");
  const button = article.querySelector("[data-group]");
  draftNotes.set(currentRun.id + ":" + button.dataset.group + ":" + article.dataset.item, event.target.value);
});
$("results").addEventListener("click", async event => {
  const expand = event.target.closest("[data-expand]");
  if (expand) {
    const text = expand.closest("article").querySelector(".result-text");
    const expanded = expand.getAttribute("aria-expanded") !== "true";
    const oldHeight = text.getBoundingClientRect().height;
    window.LegalMotion?.stopText(text);
    text.classList.toggle("text-collapsed", !expanded);
    expand.setAttribute("aria-expanded", String(expanded));
    expand.textContent = expanded ? "Thu gọn đoạn ↑" : "Đọc toàn bộ đoạn ↓";
    window.LegalMotion?.resizeText(text, oldHeight, text.getBoundingClientRect().height);
    return;
  }
  const diffTrigger = event.target.closest("[data-analyze-diff]");
  if (diffTrigger && currentRun) {
    const article = diffTrigger.closest("article");
    const box = article.querySelector(".diff-box");
    const group = currentRun.groups[Number(diffTrigger.dataset.group)];
    if (!group?.change || !box) return;
    diffTrigger.disabled = true;
    box.hidden = false;
    box.innerHTML = '<p class="muted" style="margin:0">Đang phân tích điểm khác biệt giữa luật hiện hành và đoạn nội quy…</p>';
    try {
      const data = await api("/api/analyze-diff", {
        workspace_id: currentRun.workspace_id || currentRun.dataset,
        change_id: group.change.id,
        passage_id: diffTrigger.dataset.analyzeDiff,
      });
      const sevTag = data.severity === "high" ? "Lệch mốc quy định" :
        data.severity === "medium" ? "Cần rà soát cập nhật" : "Đối chiếu điều kiện";
      const mismatchHtml = (data.mismatches && data.mismatches.length) ?
        '<div class="diff-compare-grid">' + data.mismatches.map(m =>
          '<div class="diff-compare-row">' +
            '<span class="diff-chip is-old"><small>Nội quy hiện tại</small><strong>' + esc(m.passage) + '</strong></span>' +
            '<span class="diff-arrow" aria-hidden="true">→</span>' +
            '<span class="diff-chip is-new"><small>Quy định hiện hành</small><strong>' + esc(m.expected) + '</strong></span>' +
          '</div>'
        ).join("") + '</div>' : '';
      const rewriteHtml = data.suggested_rewrite ?
        '<div class="diff-llm"><small>Đề xuất hướng sửa đổi điều khoản</small><p>' + esc(data.suggested_rewrite) + '</p></div>' : '';
      box.className = "diff-box sev-" + esc(data.severity);
      box.innerHTML =
        '<div class="diff-head">' +
          '<div class="diff-head-left"><span class="diff-sev-pill sev-' + esc(data.severity) + '">' + esc(sevTag) + '</span><strong>Đối chiếu pháp lý</strong></div>' +
          '<span class="diff-ref">' + esc(data.legal_reference) + '</span>' +
        '</div>' +
        '<div class="diff-body">' +
          mismatchHtml +
          '<ul>' + (data.findings || []).map(f => '<li>' + esc(f) + '</li>').join("") + '</ul>' +
          rewriteHtml +
          (data.llm_note ? '<div class="diff-llm"><small>Ghi chú từ mô hình cục bộ</small><p>' + esc(data.llm_note) + '</p></div>' : '') +
        '</div>' +
        '<div class="diff-foot"><small>' + esc(data.disclaimer) + '</small>' +
        (article.querySelector(".review-note") ? '<button type="button" class="button button-outline button-small diff-apply-btn" data-apply-note="' + esc(data.suggested_rewrite || data.suggested_note) + '">Chèn vào ghi chú</button>' : '') +
        '</div>';
    } catch (err) {
      box.innerHTML = '<p class="muted" style="margin:0">' + esc(err.message) + '</p>';
    } finally {
      diffTrigger.disabled = false;
    }
    return;
  }
  const topicAnalyze = event.target.closest("[data-analyze-topic]");
  if (topicAnalyze) {
    const card = topicAnalyze.closest(".topic-group-card");
    const btns = card ? [...card.querySelectorAll("[data-analyze-diff]")] : [];
    topicAnalyze.disabled = true;
    const origText = topicAnalyze.textContent;
    topicAnalyze.textContent = "Đang đối chiếu…";
    try {
      await Promise.all(btns.map(b => b.click()));
    } finally {
      setTimeout(() => { topicAnalyze.disabled = false; topicAnalyze.textContent = origText; }, 800);
    }
    return;
  }
  const copyTrigger = event.target.closest("[data-copy-summary]");
  if (copyTrigger && currentRun) {
    const article = copyTrigger.closest("article");
    const group = currentRun.groups[Number(copyTrigger.dataset.group)];
    const item = group?.results?.find(r => r.id === copyTrigger.dataset.copySummary);
    if (!item) return;
    const topicName = group.change?.display_name || group.change?.change_name || "Truy vấn riêng";
    const legalRef = group.change?.new_locator || "";
    const diffFindings = [...(article?.querySelectorAll(".diff-body li") || [])].map(li => "- " + li.textContent.trim());
    const noteVal = (article?.querySelector(".review-note")?.value || item.weak_reason || "").trim();
    const textOut = [
      "Tài liệu: " + documentTitle(item) + " (" + (item.section || item.id) + ")",
      "Quy định đối chiếu: " + topicName + (legalRef ? " — " + legalRef : ""),
      "Trích đoạn nội quy: " + item.text.slice(0, 420) + (item.text.length > 420 ? "…" : ""),
      diffFindings.length ? "Điểm khác biệt:\n" + diffFindings.join("\n") : "",
      noteVal ? "Ghi chú rà soát: " + noteVal : "",
    ].filter(Boolean).join("\n");
    try {
      await navigator.clipboard.writeText(textOut);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = textOut;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    const span = copyTrigger.querySelector("span");
    if (span) {
      const prev = span.textContent;
      span.textContent = "Đã sao chép";
      copyTrigger.classList.add("is-selected-pos");
      setTimeout(() => { span.textContent = prev; copyTrigger.classList.remove("is-selected-pos"); }, 1600);
    }
    return;
  }
  const applyNote = event.target.closest("[data-apply-note]");
  if (applyNote) {
    const article = applyNote.closest("article");
    const noteEl = article?.querySelector(".review-note");
    const decEl = article?.querySelector("details.decision");
    if (noteEl) {
      noteEl.value = applyNote.dataset.applyNote || "";
      noteEl.dispatchEvent(new Event("input", {bubbles: true}));
      if (decEl) decEl.open = true;
      noteEl.focus();
    }
    return;
  }
  const button = event.target.closest("[data-label]");
  if (!button || !currentRun || busy) return;
  const run = currentRun;
  const group = run.groups[Number(button.dataset.group)];
  const item = group.results.find(row => row.id === button.dataset.passage);
  const article = button.closest("article");
  const actions = button.closest(".actions");
  const feedback = actions.querySelector(".label-feedback");
  const reason = article.querySelector(".review-note").value.trim();
  const reviewerRole = $("reviewerRoleSelect")?.value || "reviewer";
  actions.querySelectorAll("button").forEach(node => node.disabled = true);
  feedback.textContent = "Đang lưu…";
  try {
    const data = await api("/api/label", {workspace_id:run.workspace_id || run.dataset, review_id:run.id, change_id:group.change.id,
      query_type:group.query_type, passage_id:item.id, label:button.dataset.label, reason, reviewer_role: reviewerRole});
    Object.assign(item, {weak_label:data.annotation.label, weak_reason:data.annotation.reason,
      weak_confidence:"", label_source:"USER_REVIEW", label_status:data.annotation.adjudication_status});
    if (currentRun === run) renderRun();
    await loadStatus();
  } catch (error) {
    feedback.textContent = error.message;
    actions.querySelectorAll("button").forEach(node => node.disabled = false);
  }
});

function download(kind, onlyRelevant = false) {
  if (!currentRun) return;
  const a = document.createElement("a");
  a.href = "/api/reviews/" + currentRun.id + "/" + kind + "?workspace_id=" + encodeURIComponent(currentRun.workspace_id || currentRun.dataset) + (onlyRelevant ? "&only_relevant=1" : "");
  a.download = (onlyRelevant ? "viec-can-sua." : "ra-soat.") + kind;
  a.click();
}
$("exportActionHtml")?.addEventListener("click", () => download("html", true));
$("exportDocx")?.addEventListener("click", () => {
  if (!currentRun) return;
  const hasPos = currentRun.groups.some(g => (g.results || []).some(r => categoryFor(r) === "1"));
  download("docx", hasPos);
});
$("backupDbBtn")?.addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = "/api/database/backup";
  a.download = "legal_review_backup.sqlite3";
  a.click();
});
$("compareRunsBtn")?.addEventListener("click", async () => {
  const baseId = $("compareBaseSelect")?.value, targetId = $("compareTargetSelect")?.value;
  const out = $("compareResult"), btn = $("compareRunsBtn");
  if (!baseId || !targetId || !out) return;
  if (baseId === targetId) {
    out.hidden = false;
    out.innerHTML = '<p class="muted" style="margin:0">Hãy chọn 2 lượt rà soát khác nhau để so sánh.</p>';
    return;
  }
  out.hidden = false;
  out.innerHTML = '<p class="muted" style="margin:0">Đang đối chiếu 2 lượt rà soát…</p>';
  btn.disabled = true;
  try {
    const data = await api("/api/reviews/compare?base_id=" + encodeURIComponent(baseId) + "&target_id=" + encodeURIComponent(targetId));
    const s = data.summary || {};
    const deltaSign = s.delta_relevant > 0 ? "+" : "";
    const statusMap = {
      resolved: {label: "Đã khắc phục", cls: "is-resolved"},
      improved: {label: "Giảm cảnh báo", cls: "is-improved"},
      persisting: {label: "Còn tồn đọng", cls: "is-persisting"},
      new: {label: "Phát sinh mới", cls: "is-new"},
      worsened: {label: "Tăng cảnh báo", cls: "is-new"},
      clear: {label: "Ổn định", cls: "is-clear"},
    };
    const rowsHtml = (data.topics || []).slice(0, 30).map(t => {
      const st = statusMap[t.status] || statusMap.clear;
      return '<tr><td><strong>' + esc(t.display_name) + '</strong><br><small class="muted">' + esc(t.domain_label) + '</small></td>' +
        '<td>' + t.base_relevant + '</td><td>' + t.target_relevant + '</td>' +
        '<td><span class="compare-status-pill ' + st.cls + '">' + st.label + '</span></td></tr>';
    }).join("");
    out.innerHTML =
      '<div class="compare-kpi-grid">' +
        '<div class="compare-kpi is-resolved"><span>Đã khắc phục</span><strong>' + formatNumber(s.resolved_topics) + '</strong><small>chủ đề hết cảnh báo</small></div>' +
        '<div class="compare-kpi is-persisting"><span>Còn tồn đọng</span><strong>' + formatNumber(s.persisting_topics) + '</strong><small>chủ đề giữ nguyên</small></div>' +
        '<div class="compare-kpi is-new"><span>Phát sinh / Tăng</span><strong>' + formatNumber((s.new_topics || 0) + (s.worsened_topics || 0)) + '</strong><small>chủ đề mới cần xem</small></div>' +
        '<div class="compare-kpi"><span>Biến động đoạn Liên quan</span><strong>' + deltaSign + formatNumber(s.delta_relevant) + '</strong><small>' + s.base_relevant + ' → ' + s.target_relevant + ' đoạn</small></div>' +
      '</div>' +
      (rowsHtml ? '<table class="doc-impact-table compare-table"><thead><tr><th>Chủ đề pháp luật</th><th>Trước</th><th>Sau</th><th>Trạng thái</th></tr></thead><tbody>' + rowsHtml + '</tbody></table>' :
        '<p class="muted" style="margin:10px 0 0">Không có khác biệt giữa hai lượt rà soát.</p>');
  } catch (err) {
    out.innerHTML = '<p class="muted" style="margin:0">' + esc(err.message) + '</p>';
  } finally {
    btn.disabled = false;
  }
});
$("checkCatalogBtn")?.addEventListener("click", async () => {
  const out = $("catalogCheckResult");
  const btn = $("checkCatalogBtn");
  if (!out) return;
  out.hidden = false;
  out.innerHTML = '<p class="muted" style="margin:0">Đang đối chiếu mốc hiệu lực pháp luật…</p>';
  if (btn) btn.disabled = true;
  try {
    const data = await api("/api/catalog/check");
    const days = data.days_until_refresh;
    const cat = data.catalog || {};
    const statusTone = days === null ? "neutral" : days <= 0 ? "danger" : days <= 30 ? "warn" : "ok";
    const statusText = days === null ? "Danh mục cố định" :
      days <= 0 ? "Đã đến hạn cập nhật (" + esc(cat.next_refresh_before) + ")" :
      "Còn " + days + " ngày tới kỳ rà soát (" + esc(cat.next_refresh_before) + ")";
    const domainsHtml = Object.entries(data.domains || {}).map(([name, count]) =>
      '<div class="catalog-domain-item"><span>' + esc(name) + '</span><strong>' + formatNumber(count) + '</strong></div>'
    ).join("");
    const upcoming = cat.upcoming || [];
    const upcomingHtml = upcoming.length ?
      '<div class="catalog-upcoming-list"><p class="catalog-subhead">Văn bản sắp có hiệu lực</p>' +
      upcoming.map(u => '<div class="catalog-upcoming-row"><span class="catalog-date">' + esc(u.effective_date) + '</span><span>' + esc(u.title) + '</span></div>').join("") +
      '</div>' : '';
    out.innerHTML =
      '<div class="catalog-check-head">' +
        '<span class="catalog-status-pill is-' + statusTone + '">' + statusText + '</span>' +
        '<span class="catalog-meta">Mốc danh mục: ' + esc(cat.as_of || "—") + ' · ' + formatNumber(data.total_topics) + ' chủ đề</span>' +
      '</div>' +
      '<div class="catalog-domain-grid">' + domainsHtml + '</div>' +
      upcomingHtml;
  } catch (err) {
    out.innerHTML = '<p class="muted" style="margin:0">' + esc(err.message) + '</p>';
  } finally {
    if (btn) btn.disabled = false;
  }
});
$("checkDbStatsBtn")?.addEventListener("click", async () => {
  const out = $("dbStatsResult");
  const btn = $("checkDbStatsBtn");
  if (!out) return;
  out.hidden = false;
  out.innerHTML = '<p class="muted" style="margin:0">Đang truy vấn trực tiếp CSDL SQLite…</p>';
  if (btn) btn.disabled = true;
  try {
    const data = await api("/api/database/stats?workspace_id=" + encodeURIComponent(activeWorkspace));
    const mb = (Number(data.size_bytes || 0) / (1024 * 1024)).toFixed(2);
    const tablesHtml = Object.entries(data.tables || {}).map(([name, count]) =>
      '<div class="catalog-domain-item"><span>' + esc(name) + '</span><strong>' + formatNumber(count) + '</strong></div>'
    ).join("");
    const audits = data.recent_audits || [];
    const auditHtml = audits.length ?
      '<div class="catalog-upcoming-list"><p class="catalog-subhead">Nhật ký phê duyệt gần nhất (label_audit_logs)</p>' +
      audits.slice(0, 8).map(a =>
        '<div class="catalog-upcoming-row"><span class="catalog-date">' + esc(a.annotator_id) + '</span><span>' +
        esc(a.change_id) + ' · ' + esc(a.passage_id) + ' (' + esc(a.old_label || "—") + ' → ' + esc(a.new_label) + ')' +
        (a.reason ? ' — ' + esc(a.reason.slice(0, 80)) : '') + '</span></div>'
      ).join("") + '</div>' :
      '<p class="muted" style="margin:10px 0 0;font-size:13px">Kho hiện tại chưa có lịch sử thao tác duyệt mới trong bảng label_audit_logs.</p>';
    out.innerHTML =
      '<div class="catalog-check-head">' +
        '<span class="catalog-status-pill is-ok">' + esc(data.engine) + ' · ' + esc(String(data.journal_mode || "").toUpperCase()) + ' · FK ' + (data.foreign_keys ? "ON" : "OFF") + '</span>' +
        '<span class="catalog-meta">' + esc(data.path) + ' · ' + mb + ' MB · ' + formatNumber(data.table_count) + ' bảng</span>' +
      '</div>' +
      '<div class="catalog-domain-grid">' + tablesHtml + '</div>' +
      auditHtml;
  } catch (err) {
    out.innerHTML = '<p class="muted" style="margin:0">' + esc(err.message) + '</p>';
  } finally {
    if (btn) btn.disabled = false;
  }
});
$("docImpactTable")?.addEventListener("click", event => {
  const btn = event.target.closest("[data-impact-doc]");
  if (!btn || !currentRun) return;
  if (!selectedCategory) selectedCategory = "1";
  categoryPage = 1;
  renderRun();
  if ($("filterDoc")) {
    $("filterDoc").value = btn.dataset.impactDoc;
    renderRun();
  }
  $("categoryDetails")?.scrollIntoView({behavior: "smooth", block: "start"});
});
$("export").addEventListener("click", () => download("csv"));
$("exportHtml").addEventListener("click", () => download("html"));
document.addEventListener("click", async event => {
  const button = event.target.closest("[data-run]");
  if (!button || busy) return;
  try {
    const run = await api("/api/reviews/" + button.dataset.run);
    currentRun = run;
    historical = true;
    selectedCategory = ""; categoryPage = 1;
    renderRun();
    window.LegalMotion?.categoriesChanged();
    navigate("review",{journey:"report",anchor:"resultCategories"});
  } catch (error) { notify(error.message); }
});
$("files").addEventListener("change", () => {
  const files = [...$("files").files];
  intakeQueue = files.map(file => ({file:file.name,status:"selected"}));
  $("uploadStatus").classList.remove("error");
  $("uploadStatus").textContent = files.length ? "Đã chọn " + files.length + " tệp. Bấm Tải lên và phân tích bộ tài liệu." : "";
  renderIntake();
});
$("upload").addEventListener("click",uploadAndAnalyse);
$("ingest").addEventListener("click",reanalyseFiles);
$("quickStatusChips")?.addEventListener("click", event => {
  const chip = event.target.closest("[data-status-chip]");
  if (!chip || !$("filterStatus")) return;
  $("filterStatus").value = chip.dataset.statusChip || "";
  $("filterStatus").dispatchEvent(new Event("change", {bubbles: true}));
  categoryPage = 1;
  renderRun();
});
$("loadSampleDocsBtn")?.addEventListener("click", async () => {
  if (!currentWorkspace || currentWorkspace.kind !== "company" || currentWorkspace.archived) {
    notify("Hãy tạo hoặc chọn một kho công ty ở tab Kho công ty trước khi nạp tài liệu mẫu.");
    return;
  }
  const btn = $("loadSampleDocsBtn");
  btn.disabled = true;
  $("uploadStatus").classList.remove("error");
  $("uploadStatus").textContent = "Đang nạp bộ tài liệu mẫu và tách đoạn theo Chương / Điều…";
  try {
    const res = await api("/api/workspaces/load-samples", {workspace_id: activeWorkspace});
    const count = (res.loaded_samples || []).length;
    $("uploadStatus").textContent = "Đã nạp nhanh " + count + " tệp mẫu và phân tích thành công (" + formatNumber(res.documents || 0) + " đoạn).";
    await loadWorkspaces(activeWorkspace);
    await loadStatus();
    if ($("continueReview")) $("continueReview").hidden = false;
  } catch (err) {
    $("uploadStatus").classList.add("error");
    $("uploadStatus").textContent = err.message;
  } finally {
    btn.disabled = false;
  }
});
async function init() {
  try { await loadWorkspaces(); await Promise.all([loadStatus(), loadHistory()]); }
  catch (error) {
    $("mode").textContent = "Chưa kết nối backend";
    $("connectionDot").style.background = "#d99526";
    notify(error.message + " Chạy start-app.cmd rồi mở http://127.0.0.1:8000.");
  }
}
init();

