/* Product help: read-only instructions and links to existing screens. */
function syncGuideControls() {
  document.querySelectorAll("[data-guide-go]").forEach(button => { button.disabled = busy; });
}
function renderGuideContext(status) {
  const company = status.workspace?.kind === "company";
  const ready = Boolean(canSearch);
  const legalBlocked = Boolean(status.catalog?.requires_refresh);
  const name = status.workspace?.name || "Kho đang chọn";
  $("guideWorkspaceContext").textContent = legalBlocked ?
    name + " · Danh mục pháp luật đã đến mốc cần cập nhật trước lượt rà soát mới." : company ?
    name + " · " + (ready ? formatNumber(status.documents) + " đoạn đã sẵn sàng để rà soát." :
      "Bắt đầu bằng việc tải lên và phân tích bộ tài liệu của công ty.") :
    name + " là dữ liệu minh họa. Tạo hoặc chọn kho công ty để dùng tài liệu của bạn.";
  $("guideStart").dataset.guideGo = legalBlocked ? "catalog" : !company ? "company" : ready ? "review" : "upload";
  $("guideStart").textContent = legalBlocked ? "Xem mốc cập nhật pháp luật" : !company ? "Tạo hoặc chọn kho công ty" : ready ? "Mở màn hình rà soát" : "Tải bộ tài liệu công ty";
  syncGuideControls();
}
function guideGo(action) {
  if (busy) return;
  const routes = {
    company:{page:"documents",journey:"company",anchor:"companyName"},
    workspaces:{page:"documents",journey:"company",anchor:"workspaceCards"},
    upload:{page:"documents",journey:"documents",anchor:"intakePanel"},
    sources:{page:"documents",journey:"documents",anchor:"sourcePanel"},
    review:{page:"review",journey:"review",anchor:"reviewScope"},
    reports:{page:"reports",journey:"report"},
    catalog:{page:"documents",journey:"documents",anchor:"catalogPanel"}
  };
  const target = routes[action];
  if (!target) return;
  if (action === "catalog") $("catalogPanel").open = true;
  navigate(target.page,{journey:target.journey,anchor:target.anchor});
}
document.addEventListener("click",event => {
  const action = event.target.closest("[data-guide-go]");
  if (action) { event.preventDefault(); guideGo(action.dataset.guideGo); return; }
  const section = event.target.closest("[data-guide-section]");
  if (!section) return;
  const target = $(section.dataset.guideSection);
  if (!target) return;
  if (window.LegalMotion?.scrollIntoView) window.LegalMotion.scrollIntoView(target,{block:"start"});
  else target.scrollIntoView({block:"start"});
  target.focus({preventScroll:true});
});
document.getElementById("guideSteps").addEventListener("toggle",event => {
  const opened = event.target;
  if (!opened.matches(".guide-step") || !opened.open) return;
  document.querySelectorAll("#guideSteps .guide-step").forEach(step => {
    if (step !== opened) step.open = false;
  });
},true);
document.getElementById("guideFaqSearch").addEventListener("input",event => {
  const normalize = value => String(value).toLocaleLowerCase("vi").normalize("NFD")
    .replace(/[\u0300-\u036f]/g,"").replace(/đ/g,"d").replace(/\s+/g," ").trim();
  const query = normalize(event.target.value);
  let count = 0;
  document.querySelectorAll("[data-guide-faq]").forEach(item => {
    const matches = !query || normalize(item.textContent).includes(query);
    item.hidden = !matches;
    item.open = Boolean(query && matches);
    if (matches) count++;
  });
  $("guideFaqStatus").textContent = !query ? "Bấm một câu hỏi để xem cách xử lý." :
    count ? "Tìm thấy " + count + " câu hỏi phù hợp." :
    "Không tìm thấy câu hỏi phù hợp. Thử từ khóa ngắn hơn, ví dụ: tệp, PDF, báo cáo.";
});

