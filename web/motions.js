/* Small, dependency-free interaction layer. Core data flows live in app.js. */
(() => {
  "use strict";
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const themePreference = matchMedia("(prefers-color-scheme: dark)");
  const pageAnimations = new Set();
  const textAnimations = new WeakMap();
  const nav = document.querySelector(".nav-links");
  let currentTheme = document.documentElement.dataset.theme === "dark" ? "dark" : "light";

  function animate(node, frames, options = {}) {
    if (!node || reduced.matches || typeof node.animate !== "function") return null;
    const animation = node.animate(frames, {duration:320, easing:"cubic-bezier(.22,1,.36,1)", ...options});
    activeAnimations.add(animation);
    animation.finished.then(() => activeAnimations.delete(animation),() => activeAnimations.delete(animation));
    return animation;
  }
  function updateIndicator() {
    updateJourneyIndicator();
    const selected = nav.querySelector('[aria-current="page"]');
    if (!selected) return;
    nav.style.setProperty("--nav-x", selected.offsetLeft + "px");
    nav.style.setProperty("--nav-y", selected.offsetTop + "px");
    nav.style.setProperty("--nav-width", selected.offsetWidth + "px");
    nav.style.setProperty("--nav-height", selected.offsetHeight + "px");
    nav.dataset.ready = "true";
  }
  let pageGhost = null, transitionSerial = 0;
  const activeAnimations = new Set();
  function updateJourneyIndicator() {
    const bar = document.querySelector(".journey-steps");
    const selected = bar?.querySelector(".is-current button");
    if (!selected) { if (bar) bar.dataset.inactive = "true"; return; }
    bar.dataset.inactive = "false";
    const parent = bar.getBoundingClientRect(), target = selected.getBoundingClientRect();
    bar.style.setProperty("--journey-x",(target.left-parent.left)+"px");
    bar.style.setProperty("--journey-y",(target.top-parent.top)+"px");
    bar.style.setProperty("--journey-width",target.width+"px");
    bar.style.setProperty("--journey-height",target.height+"px");
    bar.dataset.ready = "true";
  }
  function clearPageTransition() {
    transitionSerial++;
    for (const animation of pageAnimations) animation.cancel();
    pageAnimations.clear();
    pageGhost?.remove();
    pageGhost = null;
    delete document.body.dataset.pageTransition;
  }
  function trackPage(animation) {
    if (!animation) return;
    pageAnimations.add(animation);
    animation.finished.then(() => pageAnimations.delete(animation),() => pageAnimations.delete(animation));
  }
  function transitionPage(previous, next, commit, direction = 1) {
    clearPageTransition();
    const serial = transitionSerial;
    let snapshot = null;
    if (!reduced.matches && previous && !previous.hidden && typeof next.animate === "function") {
      const rect = previous.getBoundingClientRect();
      snapshot = previous.cloneNode(true);
      snapshot.removeAttribute("id");
      snapshot.removeAttribute("hidden");
      snapshot.classList.remove("page-view");
      snapshot.classList.add("motion-page-snapshot");
      snapshot.setAttribute("aria-hidden","true");
      snapshot.setAttribute("inert","");
      snapshot.querySelectorAll("[id]").forEach(node => node.removeAttribute("id"));
      snapshot.querySelectorAll("[name]").forEach(node => node.removeAttribute("name"));
      const before = previous.querySelectorAll("input,textarea,select");
      snapshot.querySelectorAll("input,textarea,select").forEach((node,index) => {
        if (node.type !== "file") node.value = before[index].value;
        if ("checked" in node) node.checked = before[index].checked;
      });
      Object.assign(snapshot.style,{
        position:"absolute",left:rect.left+"px",top:rect.top+"px",width:rect.width+"px",
        margin:"0",pointerEvents:"none"
      });
      pageGhost = document.createElement("div");
      pageGhost.className = "page-motion-layer";
      pageGhost.setAttribute("aria-hidden","true");
      pageGhost.setAttribute("inert","");
      const header = document.querySelector(".topbar")?.getBoundingClientRect();
      pageGhost.style.clipPath = "inset("+Math.max(0,header?.bottom || 0)+"px 0 0 0)";
      pageGhost.append(snapshot);
    }
    commit();
    updateIndicator();
    if (reduced.matches) return;
    document.body.dataset.pageTransition = "true";
    if (pageGhost) {
      document.body.append(pageGhost);
      trackPage(animate(snapshot,[
        {opacity:1,transform:"translateX(0) scale(1)"},
        {opacity:0,transform:"translateX("+(-direction*12)+"px) scale(.995)"}
      ],{duration:190,easing:"cubic-bezier(.4,0,1,1)",fill:"both"}));
    }
    const incoming = animate(next,[
      {opacity:0,transform:"translateX("+(direction*20)+"px) scale(.995)"},
      {opacity:1,transform:"translateX(0) scale(1)"}
    ],{duration:340,easing:"cubic-bezier(.22,.8,.2,1)"});
    trackPage(incoming);
    const finish = () => { if (serial === transitionSerial) clearPageTransition(); };
    if (incoming) incoming.finished.then(finish,finish);
    else finish();
  }
  function scrollIntoView(node, options = {}) {
    if (!node || node.hidden) return;
    node.scrollIntoView({...options,behavior:reduced.matches ? "instant" : "smooth"});
  }
  function panelChange(node, update, options = {}) {
    if (!node) { update(); return; }
    const before = node.getBoundingClientRect().height;
    stopText(node);
    update();
    if (reduced.matches || node.hidden) return;
    const after = node.getBoundingClientRect().height;
    resizeText(node,before,after);
    const content = options.contentSelector && node.querySelector(options.contentSelector);
    if (content && !content.hidden) animate(content,[
      {opacity:.35,transform:"translateY(5px)"},
      {opacity:1,transform:"translateY(0)"}
    ],{duration:240});
  }


  function enterPage(page) {
    clearPageTransition();
    updateIndicator();
    if (!page || reduced.matches) return;
    trackPage(animate(page,[
      {opacity:.25,transform:"translateY(8px)"},
      {opacity:1,transform:"translateY(0)"}
    ],{duration:300}));
  }

  function categoriesChanged() {
    if (reduced.matches || document.getElementById("page-review").hidden) return;
    document.querySelectorAll(".category-card").forEach((node,index) => {
      animate(node,[{opacity:.2,transform:"translateY(7px)"},{opacity:1,transform:"translateY(0)"}],
        {duration:330,delay:index*35});
    });
  }
  function resultsChanged() {
    if (reduced.matches || document.getElementById("page-review").hidden) return;
    const results = document.querySelectorAll("#results .result");
    [...results].slice(0,6).forEach((node,index) => {
      animate(node, [{opacity:.25,transform:"translateY(7px)"},{opacity:1,transform:"translateY(0)"}],
        {duration:340,delay:index*22});
    });
  }
  function stopText(node) {
    const existing = textAnimations.get(node);
    if (existing) {
      existing.animation.cancel();
      node.style.overflow = existing.overflow;
      textAnimations.delete(node);
    }
  }
  function resizeText(node, from, to) {
    if (reduced.matches || Math.abs(to-from)<1) return;
    const overflow = node.style.overflow;
    node.style.overflow = "hidden";
    const animation = animate(node, [{height:from+"px"},{height:to+"px"}], {duration:290});
    if (!animation) { node.style.overflow = overflow; return; }
    const entry = {animation,overflow};
    textAnimations.set(node,entry);
    const finish = () => {
      if (textAnimations.get(node) === entry) {
        node.style.overflow = overflow;
        textAnimations.delete(node);
      }
    };
    animation.finished.then(finish,finish);
  }
  window.LegalMotion = {enterPage, transitionPage, panelChange, scrollIntoView,
    categoriesChanged, resultsChanged, stopText, resizeText, updateIndicator, updateJourneyIndicator};
  const resize = new ResizeObserver(updateIndicator);
  resize.observe(nav);
  const journeyBar = document.querySelector(".journey-steps");
  if (journeyBar) resize.observe(journeyBar);
  nav.querySelectorAll("a").forEach(link => resize.observe(link));
  window.addEventListener("resize",updateIndicator,{passive:true});
  reduced.addEventListener("change",() => {
    if (reduced.matches) {
      clearPageTransition();
      for (const animation of activeAnimations) animation.cancel();
    }
    updateIndicator();
  });

  function setTheme(theme, persist = false) {
    currentTheme = theme;
    document.documentElement.dataset.theme = theme;
    if (persist) { try { localStorage.setItem("legalReviewTheme",theme); } catch {} }
    const dark = theme === "dark";
    const button = document.getElementById("themeToggle");
    button.setAttribute("aria-pressed",String(dark));
    button.setAttribute("aria-label",dark ? "Bật giao diện sáng" : "Bật giao diện tối");
    button.querySelector("use").setAttribute("href",dark ? "#i-sun" : "#i-moon");
    document.getElementById("themeColor").setAttribute("content",dark ? "#131b29" : "#f5f5f7");
    if (persist) animate(button.querySelector("svg"),[{transform:"rotate(-30deg) scale(.8)",opacity:.4},{transform:"rotate(0) scale(1)",opacity:1}],{duration:300});
  }
  document.getElementById("themeToggle").addEventListener("click",() => setTheme(currentTheme === "dark" ? "light" : "dark",true));
  themePreference.addEventListener("change",event => {
    let saved = "";
    try { saved = localStorage.getItem("legalReviewTheme") || ""; } catch {}
    if (!saved) setTheme(event.matches ? "dark" : "light");
  });
  setTheme(currentTheme);

  // A compact command palette routes to the actual app pages and workspaces.
  const palette = document.getElementById("commandPalette");
  const input = document.getElementById("commandSearch");
  const list = document.getElementById("commandList");
  const trigger = document.getElementById("commandButton");
  let commands = [], selectedIndex = 0;
  const normalize = value => String(value).toLocaleLowerCase("vi").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/đ/g,"d");
  function availableCommands() {
    return [
      {label:"Tổng quan",detail:"Số liệu và hoạt động gần đây",icon:"grid",page:"overview"},
      {label:"Rà soát chính sách",detail:"Tìm và đối chiếu các đoạn văn bản",icon:"search",page:"review"},
      {label:"Kho tài liệu",detail:"Tạo kho công ty và nạp tài liệu",icon:"folder",page:"documents"},
      {label:"Báo cáo đã lưu",detail:"Xem lịch sử và xuất kết quả",icon:"file",page:"reports"},
      {label:"Hướng dẫn sử dụng",detail:"6 bước bắt đầu, đọc kết quả và xử lý vướng mắc",icon:"help",page:"guide"},
      ...workspaceRows.filter(row => !row.archived).map(row => ({
        label:row.name, detail:row.id === activeWorkspace ? "Kho đang sử dụng" : "Chuyển sang kho này",
        icon:"folder", workspace:row.id, disabled:busy
      }))
    ];
  }
  function setSelected(index) {
    if (!commands.length) { input.removeAttribute("aria-activedescendant"); return; }
    selectedIndex = (index + commands.length) % commands.length;
    list.querySelectorAll("[data-command-index]").forEach((node,i) => node.setAttribute("aria-selected",String(i === selectedIndex)));
    const selected = list.querySelector('[data-command-index="'+selectedIndex+'"]');
    input.setAttribute("aria-activedescendant",selected.id);
    selected.scrollIntoView({block:"nearest",behavior:"instant"});
  }
  function renderCommands() {
    const query = normalize(input.value.trim());
    commands = availableCommands().filter(item => normalize(item.label+" "+item.detail).includes(query));
    list.innerHTML = commands.length ? commands.map((item,index) =>
      '<button type="button" class="command-option" role="option" id="command-option-'+index+'" data-command-index="'+index+
      '" aria-selected="false" tabindex="-1"'+(item.disabled ? ' disabled aria-disabled="true"' : '')+'>'+
      icon(item.icon)+'<span><strong>'+esc(item.label)+'</strong><small>'+esc(item.detail)+'</small></span><span class="command-enter" aria-hidden="true">↵</span></button>'
    ).join("") : '<p class="muted" style="padding:12px">Không có màn hình hoặc kho phù hợp.</p>';
    setSelected(0);
  }
  function openPalette() {
    if (palette.open) { closePalette(); return; }
    input.value = "";
    palette.showModal();
    input.setAttribute("aria-expanded","true");
    renderCommands();
    input.focus();
    animate(palette,[{opacity:0,transform:"translateY(-6px) scale(.98)"},{opacity:1,transform:"translateY(0) scale(1)"}],{duration:240});
  }
  function closePalette() {
    input.setAttribute("aria-expanded","false");
    palette.close();
  }
  function execute(index) {
    const item = commands[index];
    if (!item || item.disabled) return;
    closePalette();
    if (item.page) navigate(item.page);
    if (item.workspace) switchWorkspace(item.workspace);
  }
  trigger.addEventListener("click",openPalette);
  input.addEventListener("input",renderCommands);
  input.addEventListener("keydown",event => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault(); setSelected(selectedIndex + (event.key === "ArrowDown" ? 1 : -1));
    } else if (event.key === "Enter") {
      event.preventDefault(); execute(selectedIndex);
    }
  });
  list.addEventListener("click",event => {
    const option = event.target.closest("[data-command-index]");
    if (option) execute(Number(option.dataset.commandIndex));
  });
  list.addEventListener("pointermove",event => {
    const option = event.target.closest("[data-command-index]");
    if (option && Number(option.dataset.commandIndex) !== selectedIndex) setSelected(Number(option.dataset.commandIndex));
  });
  document.getElementById("closeCommand").addEventListener("click",closePalette);
  palette.addEventListener("cancel",event => { event.preventDefault(); closePalette(); });
  palette.addEventListener("click",event => {
    if (event.target !== palette) return;
    const rect = palette.getBoundingClientRect();
    if (event.clientX<rect.left || event.clientX>rect.right || event.clientY<rect.top || event.clientY>rect.bottom) closePalette();
  });
  palette.addEventListener("close",() => input.setAttribute("aria-expanded","false"));
  document.addEventListener("keydown",event => {
    if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === "k") {
      event.preventDefault(); openPalette();
    }
  });

  // Opening details animates the revealed content without delaying native state.
  document.addEventListener("toggle",event => {
    if (!(event.target instanceof HTMLDetailsElement) || !event.target.open || reduced.matches) return;
    [...event.target.children].filter(node => node.tagName !== "SUMMARY").slice(0,4).forEach(node => {
      animate(node,[{opacity:0,transform:"translateY(-3px)"},{opacity:1,transform:"translateY(0)"}],{duration:250});
    });
  },true);
  ["statDocs","statSources","statChanges","statReviewed"].forEach(id => {
    const node = document.getElementById(id);
    new MutationObserver(() => {
      if (!node.closest(".page-view").hidden) animate(node,[{opacity:.4,transform:"translateY(3px)"},{opacity:1,transform:"translateY(0)"}],{duration:300});
    }).observe(node,{childList:true});
  });
  const message = document.getElementById("globalMessage");
  new MutationObserver(() => {
    if (!message.hidden) animate(message,[{opacity:0,transform:"translateY(-5px)"},{opacity:1,transform:"translateY(0)"}],{duration:260});
  }).observe(message,{attributes:true,attributeFilter:["hidden"]});
  requestAnimationFrame(() => enterPage(document.querySelector(".page-view:not([hidden])")));
})();

