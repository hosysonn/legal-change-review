/* Guided workflow helpers; no model loading or external services. */
let enterpriseStatus = null;
let activeJourney = "";
let intakeQueue = [];
const changeScopeStates = new Map();

function updateJourney() {
  if (!enterpriseStatus || !currentWorkspace) return;
  const company = currentWorkspace.kind === "company";
  const intake = enterpriseStatus.intake;
  const legalBlocked = Boolean(enterpriseStatus.catalog?.requires_refresh);
  const ready = Boolean(canSearch);
  const hasRun = Boolean(currentRun && (currentRun.workspace_id || currentRun.dataset) === activeWorkspace);
  const stage = !company ? 0 : legalBlocked ? 2 : !ready ? 1 : !hasRun ? 2 : 3;
  const steps = ["company","documents","review","report"];
  const selected = activePage === "guide" ? -1 : steps.includes(activeJourney) ? steps.indexOf(activeJourney) : stage;
  steps.forEach((name,index) => {
    const step = $("journey-" + name);
    step.classList.toggle("is-done",index < stage);
    step.classList.toggle("is-current",index === selected);
    step.querySelector("button").setAttribute("aria-pressed",String(index === selected));
    if (index === selected) step.setAttribute("aria-current","step");
    else step.removeAttribute("aria-current");
  });
  window.LegalMotion?.updateJourneyIndicator();
  $("journeyContext").textContent = !company ?
    "Bạn đang xem dữ liệu minh họa. Tạo kho riêng để bắt đầu với tài liệu doanh nghiệp." :
    currentWorkspace.name + " · " + (intake?.pending ?
      intake.pending + " tệp chờ phân tích" : !enterpriseStatus.documents ?
      "Chưa có tài liệu đọc được" : formatNumber(enterpriseStatus.documents) + " đoạn đã phân tích") +
      (intake?.failed ? " · " + intake.failed + " tệp cần kiểm tra lỗi" : "");
  $("journeyNext").textContent = ["Tạo kho doanh nghiệp","Tải / xử lý bộ tài liệu","Chọn thay đổi đối chiếu","Xem kết quả rà soát"][stage];
  $("journeyNext").dataset.stage = String(stage);
  $("journeyNext").disabled = busy;
  $("continueReview").hidden = !ready;
  $("continueReview").disabled = busy;
  $("reviewReadiness").classList.toggle("needs-action",!ready);
  $("reviewReadiness").textContent = legalBlocked ?
    "Danh mục pháp luật đã đến mốc cần cập nhật; lượt rà soát mới tạm khóa để tránh dùng phiên bản cũ." : !ready ?
    "Bộ tài liệu chưa sẵn sàng. Vào Kho tài liệu để tải lên hoặc xử lý các tệp đang chờ." :
    currentWorkspace.name + " · " + formatNumber(enterpriseStatus.documents) + " đoạn sẵn sàng." +
    (intake?.failed ? " Có " + intake.failed + " tệp lỗi chưa được đưa vào rà soát." : "");
}

function workflowAction(action) {
  if (busy) return;
  if (action === "next") action = ["company","documents","review","result"][Number($("journeyNext").dataset.stage || 0)];
  if (action === "company") navigate("documents",{journey:"company",anchor:"companyName"});
  else if (action === "documents") navigate("documents",{journey:"documents",anchor:"intakePanel"});
  else if (action === "report") navigate("reports",{journey:"report"});
  else if (action === "result") navigate("review",{journey:"report",anchor:"resultCategories"});
  else navigate("review",{journey:"review"});
}
document.addEventListener("click",event => {
  const button = event.target.closest("[data-workflow]");
  if (button) { event.preventDefault(); workflowAction(button.dataset.workflow); }
});

const DOMAIN_LABELS = {
  labor: "Lao động & Nhân sự",
  tax_accounting: "Thuế, Kế toán & Hóa đơn",
  data_cyber: "Dữ liệu & An toàn thông tin",
  corporate: "Doanh nghiệp & Quản trị",
  commerce_consumer: "Thương mại & Người tiêu dùng",
  ip_contract: "Sở hữu trí tuệ & Hợp đồng",
  safety_env: "ATVSLĐ, PCCC & Môi trường",
  procurement_investment: "Đấu thầu, Mua sắm & Đầu tư",
  custom: "Quy định tự thêm",
};
function domainOf(row) { return row.domain || "labor"; }
function domainLabelOf(row) { return row.domain_label || DOMAIN_LABELS[domainOf(row)] || "Lao động & Nhân sự"; }

function saveChangeScope() {
  const selected = [...$("changeChecklist").querySelectorAll("input:checked")].map(input => input.value);
  const domain = $("domainFilter")?.value || "";
  changeScopeStates.set(activeWorkspace,{scope:$("reviewScope").value,selected,domain});
}
function syncChangeScope() {
  const selected = [...$("changeChecklist").querySelectorAll("input:checked")];
  const scoped = $("reviewScope").value === "selected";
  $("scopeDetails").hidden = !scoped;
  $("scopeCount").textContent = "(" + selected.length + "/" + changes.length + ")";
  $("batch").textContent = scoped ? "Rà soát " + selected.length + " thay đổi đã chọn →" : "Rà soát tất cả thay đổi →";
  $("reviewScope").disabled = busy;
  if ($("domainFilter")) $("domainFilter").disabled = busy;
  $("changeChecklist").querySelectorAll("input").forEach(input => { input.disabled = busy; });
  $("selectAllChanges").disabled = $("clearChanges").disabled = busy;
  $("batch").disabled = busy || !canSearch || (scoped && !selected.length);
  const canCustom = currentWorkspace?.kind === "company" && !currentWorkspace.archived && !busy;
  document.querySelectorAll("[data-open-custom-rule]").forEach(btn => { btn.disabled = !canCustom; });
}
function applyDomainFilter(autoSelectDomain = false) {
  const df = $("domainFilter");
  const domain = df ? df.value : "";
  const visible = domain ? changes.filter(row => domainOf(row) === domain) : changes;
  const currentSingle = $("change").value;
  $("change").innerHTML = visible.map(row => '<option value="' + esc(row.id) + '">' + esc(row.display_name || row.change_name) + '</option>').join("");
  if (visible.some(row => row.id === currentSingle)) $("change").value = currentSingle;
  if (typeof showLaw === "function") showLaw();
  $("changeChecklist").querySelectorAll("label.change-choice").forEach(label => {
    const match = !domain || label.dataset.domain === domain;
    label.hidden = !match;
    if (autoSelectDomain) {
      const input = label.querySelector("input");
      if (input) input.checked = match;
    }
  });
  if (autoSelectDomain) {
    $("reviewScope").value = domain ? "selected" : "all";
    saveChangeScope();
  }
  syncChangeScope();
}
function renderCustomRules() {
  const list = $("customRulesList");
  if (!list) return;
  const company = currentWorkspace?.kind === "company" && !currentWorkspace.archived;
  const custom = changes.filter(row => String(row.id || "").startsWith("CUSTOM-"));
  $("customRulesHint").textContent = company ?
    (custom.length ? "Có " + custom.length + " quy định riêng trong kho " + currentWorkspace.name + "." :
      "Chưa có quy định riêng. Bấm + Thêm quy định để nhập thêm thông tư hoặc quy chế nội bộ.") :
    "Hãy tạo hoặc chọn kho công ty để thêm quy định đối chiếu riêng.";
  list.innerHTML = custom.map(row =>
    '<li class="custom-rule-item"><div><strong>' + esc(row.display_name || row.change_name) +
    '</strong><small>' + esc(domainLabelOf(row)) + ' · ' + esc(row.new_locator || "") +
    ' · hiệu lực ' + esc(row.effective_date || "") + '</small></div>' +
    (company ? '<button type="button" class="text-button danger-text" data-delete-rule="' + esc(row.id) + '">Xóa</button>' : '') +
    '</li>').join("");
}
function renderChangeScope() {
  const saved = changeScopeStates.get(activeWorkspace);
  const selected = new Set(saved?.selected || changes.map(row => row.id));
  const df = $("domainFilter");
  if (df) {
    const counts = new Map();
    changes.forEach(row => {
      const key = domainOf(row);
      counts.set(key, (counts.get(key) || 0) + 1);
    });
    const order = ["labor", "tax_accounting", "data_cyber", "corporate", "commerce_consumer", "ip_contract", "safety_env", "procurement_investment", "custom"];
    const keys = [...counts.keys()].sort((a, b) => (order.indexOf(a) + 99) % 100 - (order.indexOf(b) + 99) % 100);
    df.innerHTML = '<option value="">Tất cả lĩnh vực (' + changes.length + ')</option>' +
      keys.map(k => '<option value="' + esc(k) + '">' + esc(DOMAIN_LABELS[k] || k) + ' (' + counts.get(k) + ')</option>').join("");
    df.value = saved?.domain && counts.has(saved.domain) ? saved.domain : "";
  }
  $("reviewScope").value = saved?.scope || "all";
  $("changeChecklist").innerHTML = changes.map(row =>
    '<label class="change-choice" data-domain="' + esc(domainOf(row)) + '"><input type="checkbox" value="' + esc(row.id) + '"' +
    (selected.has(row.id) ? " checked" : "") + '><span>' + esc(row.display_name || row.change_name || row.id) +
    '</span></label>').join("");
  applyDomainFilter(false);
  renderCustomRules();
}
document.getElementById("reviewScope").addEventListener("change",() => { saveChangeScope(); syncChangeScope(); });
document.getElementById("domainFilter")?.addEventListener("change",() => { applyDomainFilter(true); });
document.getElementById("changeChecklist").addEventListener("change",() => { saveChangeScope(); syncChangeScope(); });
for (const [id,checked] of [["selectAllChanges",true],["clearChanges",false]]) {
  document.getElementById(id).addEventListener("click",() => {
    $("changeChecklist").querySelectorAll("label.change-choice:not([hidden]) input").forEach(input => { input.checked = checked; });
    saveChangeScope(); syncChangeScope();
  });
}

// Custom regulation dialog handlers
const customRuleDialog = document.getElementById("customRuleDialog");
document.addEventListener("click", async event => {
  const openBtn = event.target.closest("[data-open-custom-rule]");
  if (openBtn && customRuleDialog) {
    event.preventDefault();
    if (currentWorkspace?.kind !== "company" || currentWorkspace.archived) return;
    $("customRuleError").textContent = "";
    $("customRuleWorkspaceNote").textContent = "Lưu riêng cho kho: " + currentWorkspace.name;
    if (!$("ruleEffectiveDate").value) $("ruleEffectiveDate").value = new Date().toISOString().slice(0, 10);
    customRuleDialog.showModal();
    $("ruleTitle").focus();
    return;
  }
  const delBtn = event.target.closest("[data-delete-rule]");
  if (delBtn && !busy) {
    event.preventDefault();
    busy = true; syncControls();
    try {
      await api("/api/changes/delete", {change_id: delBtn.dataset.deleteRule});
      changeScopeStates.delete(activeWorkspace);
      await loadStatus();
      notify("Đã xóa quy định riêng khỏi kho.");
    } catch (err) { notify(err.message); }
    finally { busy = false; syncControls(); }
  }
});
document.getElementById("closeCustomRule")?.addEventListener("click", () => customRuleDialog?.close());
document.getElementById("cancelCustomRule")?.addEventListener("click", () => customRuleDialog?.close());
document.getElementById("ruleFileInput")?.addEventListener("change", async event => {
  const file = event.target.files?.[0];
  if (!file) return;
  $("ruleFileStatus").textContent = "Đang đọc tệp " + file.name + "…";
  $("customRuleError").textContent = "";
  try {
    const buffer = await file.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    const res = await api("/api/changes/extract-file", {name: file.name, data: btoa(binary)});
    $("ruleNewText").value = res.text || "";
    if (!$("ruleTitle").value.trim() && res.suggested_title) $("ruleTitle").value = res.suggested_title;
    $("ruleFileStatus").textContent = "Đã trích " + formatNumber(res.characters) + " ký tự từ " + res.filename + (res.truncated ? " (đã rút gọn 3.800 ký tự đầu)." : ".");
  } catch (err) {
    $("ruleFileStatus").textContent = "";
    $("customRuleError").textContent = err.message;
  } finally {
    event.target.value = "";
  }
});
document.getElementById("customRuleForm")?.addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  $("customRuleError").textContent = "";
  busy = true; $("saveCustomRule").disabled = true; syncControls();
  try {
    const res = await api("/api/changes/add", {
      domain: $("ruleDomain").value,
      display_name: $("ruleTitle").value,
      new_locator: $("ruleNewLocator").value,
      new_text: $("ruleNewText").value,
      change_query: $("ruleChangeQuery").value,
      old_text: $("ruleOldText").value,
      source_url: $("ruleSourceUrl").value,
      effective_date: $("ruleEffectiveDate").value,
    });
    event.target.reset();
    customRuleDialog?.close();
    changeScopeStates.delete(activeWorkspace);
    await loadStatus();
    notify("Đã thêm quy định riêng: " + (res.change?.display_name || ""));
  } catch (err) {
    $("customRuleError").textContent = err.message;
  } finally {
    busy = false; $("saveCustomRule").disabled = false; syncControls();
  }
});

function renderIntake() {
  const rows = intakeQueue.length ? intakeQueue : (enterpriseStatus?.intake?.files || []);
  const phases = {selected:"Đã chọn",uploading:"Đang tải lên…",saved:"Đã lưu, chờ phân tích",
    pending:"Chờ phân tích",indexed:"Đã phân tích",failed:"Chưa xử lý được"};
  $("intakeFiles").innerHTML = rows.map(row =>
    '<li class="intake-file" data-state="' + esc(row.status) + '">' + icon("file") + '<div><strong>' +
    esc(row.file) + '</strong><p>' + esc(phases[row.status] || row.status) +
    (row.status === "indexed" ? " · " + Number(row.passages || 0) + " đoạn" : "") +
    (row.duplicate ? " · Tệp trùng đã có trong kho" : "") +
    (row.error ? " · " + esc(row.error) : "") + '</p></div></li>').join("");
}

function clearResultsAfterIntake() {
  workspaceStates.delete(activeWorkspace);
  emptyWorkspaceResults();
  $("summary").textContent = "Bộ tài liệu đã thay đổi. Hãy chạy lượt rà soát mới.";
}

async function analyseStoredFiles(workspaceId) {
  $("uploadStatus").textContent = "Đang đọc bộ tài liệu, tách điều khoản và tạo gợi ý…";
  try {
    const data = await api("/api/ingest",{workspace_id:workspaceId});
    const indexed = new Map(data.file_results.map(row => [row.file,row]));
    for (const row of intakeQueue) {
      const processed = indexed.get(row.saved || row.file);
      if (processed && row.status !== "failed") Object.assign(row,{
        status:processed.status,passages:processed.passages,error:processed.error});
    }
    $("uploadStatus").textContent = "Đã phân tích " + data.files + " tệp thành " + data.documents +
      " đoạn. Giữ " + data.preserved_reviews + " đánh giá đã sửa." +
      (data.warnings.length ? " Có " + data.warnings.length + " tệp lỗi; xem chi tiết bên dưới." : "") +
      " Tiếp theo: chọn thay đổi pháp luật để rà soát.";
    $("uploadStatus").classList.toggle("error",Boolean(data.warnings.length));
    clearResultsAfterIntake();
    return data;
  } catch (error) {
    const state = await api("/api/status").catch(() => null);
    const indexed = new Map((state?.intake?.files || []).map(row => [row.file,row]));
    for (const row of intakeQueue) {
      const item = indexed.get(row.saved || row.file);
      if (item) Object.assign(row,{status:item.status,passages:item.passages,error:item.error});
    }
    throw error;
  }
}

async function uploadAndAnalyse() {
  if (busy) return;
  const files = [...$("files").files];
  const status = $("uploadStatus");
  if (!files.length) { status.textContent = "Hãy chọn ít nhất một tệp."; return; }
  const workspaceId = activeWorkspace;
  intakeQueue = files.map(file => ({file:file.name,status:"selected"}));
  busy = true; syncControls(); renderIntake();
  status.classList.remove("error");
  let completed = 0;
  try {
    for (let index=0; index<files.length; index++) {
      const file = files[index], row = intakeQueue[index];
      try {
        if (!/\.(docx|txt|pdf)$/i.test(file.name)) throw new Error("Chỉ nhận PDF, DOCX hoặc TXT.");
        if (!file.size) throw new Error("Tệp rỗng.");
        if (file.size > 20*1024*1024) throw new Error("Tệp vượt quá 20 MB.");
        row.status = "uploading"; renderIntake();
        status.textContent = "Đang tải tệp " + (index+1) + "/" + files.length + "…";
        const encoded = await new Promise((resolve,reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(",")[1]);
          reader.onerror = () => reject(new Error("Không đọc được tệp trên máy."));
          reader.readAsDataURL(file);
        });
        const response = await api("/api/upload",{workspace_id:workspaceId,name:file.name,data:encoded});
        Object.assign(row,{status:"saved",saved:response.saved,duplicate:response.duplicate});
        completed++;
      } catch (error) { Object.assign(row,{status:"failed",error:error.message}); }
      renderIntake();
    }
    $("files").value = "";
    if (completed) {
      clearResultsAfterIntake();
      await analyseStoredFiles(workspaceId);
    } else status.textContent = "Chưa tải được tệp nào. Kiểm tra lỗi của từng tệp bên dưới.";
    const failed = intakeQueue.filter(row => row.status === "failed").length;
    if (failed) {
      status.classList.add("error");
      if (completed) status.textContent += " " + failed + " tệp trong lần chọn này chưa xử lý được.";
    }
  } catch (error) { status.classList.add("error"); status.textContent = error.message; }
  finally {
    try { await loadWorkspaces(workspaceId); await loadStatus(); }
    catch (error) { notify("Không cập nhật được trạng thái kho: " + error.message); }
    busy = false; syncControls(); renderWorkspaceCards(); renderIntake();
  }
}

async function reanalyseFiles() {
  if (busy) return;
  busy = true; syncControls();
  $("uploadStatus").classList.remove("error");
  intakeQueue = [];
  try { await analyseStoredFiles(activeWorkspace); }
  catch (error) { $("uploadStatus").classList.add("error"); $("uploadStatus").textContent = error.message; }
  finally {
    try { await loadWorkspaces(activeWorkspace); await loadStatus(); }
    catch (error) { notify(error.message); }
    busy = false; syncControls(); renderWorkspaceCards(); renderIntake();
  }
}


function renderLawCatalog(status) {
  const catalog = status.catalog || {};
  const date = value => String(value || "").split("-").reverse().join("/");
  const checked = catalog.mode === "source_checked_snapshot";
  $("lawCatalogStatus").textContent = checked ?
    changes.length + " chủ đề đối chiếu · nguồn kiểm tra ngày " + date(catalog.as_of) +
    " · có cảnh báo thay đổi sắp áp dụng. " +
    (catalog.requires_refresh ? "Đã đến mốc cần cập nhật danh mục." : "Đây là bản dữ liệu có mốc kiểm tra, không phải nguồn cập nhật tự động.") :
    changes.length + " ca nghiên cứu lịch sử. Chọn kho công ty hoặc kho PVN để dùng danh mục đã cập nhật.";
  $("lawCatalogStatus").classList.toggle("needs-action",Boolean(catalog.requires_refresh));
  const upcoming = catalog.upcoming || [];
  $("catalogInfo").innerHTML = '<p>' + esc(catalog.scope || "Danh mục của kho đang chọn.") + '</p>' +
    (checked ? '<p><b>Kiểm tra nguồn: ' + esc(date(catalog.as_of)) + '</b> · phiên bản ' +
      esc(catalog.version) + '. Tóm tắt chưa qua rà soát pháp lý độc lập.</p>' : "") +
    '<ol class="legal-topic-list">' + changes.map(row => '<li><strong>' +
      esc(row.display_name || row.change_name || row.id) + '</strong><small>' +
      esc(row.current_law_title || row.new_locator || "") +
      (row.checked_on ? ' · kiểm tra ' + esc(date(row.checked_on)) : "") + '</small>' +
      sourceLink(row.source_url,"Đọc nguồn đối chiếu ↗") + '</li>').join("") + '</ol>' +
    (upcoming.length ? '<h3>Đã ban hành, sắp áp dụng</h3><ul class="legal-upcoming">' +
      upcoming.map(item => '<li><b>' + esc(item.title) + '</b><p>Áp dụng từ ' +
        esc(date(item.effective_date)) + ' · ' + esc(item.note) + '</p>' +
        sourceLink(item.source_url,"Đọc nguồn ↗") + '</li>').join("") + '</ul>' : "");
}
