/* Sub-tab navigation and clean page-state syncing for Legal Review. */
(() => {
  const GROUPS = {
    docs: {
      defaultTab: "intake",
      panes: {
        intake: "docPaneIntake",
        sources: "docPaneSources",
        companies: "docPaneCompanies",
      },
    },
    review: {
      defaultTab: "batch",
      panes: {
        batch: "reviewPaneBatch",
        single: "reviewPaneSingle",
      },
    },
    guide: {
      defaultTab: "steps",
      panes: {
        steps: "guidePaneSteps",
        results: "guidePaneResults",
        faq: "guidePaneFaq",
      },
    },
  };

  function activateSubtab(groupName, tabName) {
    const group = GROUPS[groupName];
    if (!group || !group.panes[tabName]) return;
    document.querySelectorAll(`[data-subtab-group="${groupName}"]`).forEach(btn => {
      const selected = btn.dataset.subtab === tabName;
      btn.setAttribute("aria-selected", String(selected));
    });
    Object.entries(group.panes).forEach(([key, paneId]) => {
      const pane = document.getElementById(paneId);
      if (pane) pane.hidden = key !== tabName;
    });
  }

  window.activateSubtab = activateSubtab;

  // Sync active page attribute on <body> so CSS can contextualize the workflow stepper.
  function syncActivePageAttr() {
    const visible = document.querySelector(".page-view:not([hidden])");
    if (visible && visible.id.startsWith("page-")) {
      document.body.dataset.activePage = visible.id.slice(5);
    }
  }

  // Click handler for segmented sub-tabs
  document.addEventListener("click", event => {
    const btn = event.target.closest("[data-subtab][data-subtab-group]");
    if (btn) {
      event.preventDefault();
      activateSubtab(btn.dataset.subtabGroup, btn.dataset.subtab);
      return;
    }

    // Intercept workflow & guide shortcut clicks so the right sub-tab opens automatically.
    const wf = event.target.closest("[data-workflow]");
    if (wf) {
      let action = wf.dataset.workflow;
      if (action === "next") {
        const nextBtn = document.getElementById("journeyNext");
        action = ["company", "documents", "review", "result"][Number(nextBtn?.dataset.stage || 0)];
      }
      if (action === "company") activateSubtab("docs", "companies");
      else if (action === "documents") activateSubtab("docs", "intake");
    }

    const guide = event.target.closest("[data-guide-go]");
    if (guide) {
      const act = guide.dataset.guideGo;
      if (act === "company" || act === "workspaces") activateSubtab("docs", "companies");
      else if (act === "upload") activateSubtab("docs", "intake");
      else if (act === "sources" || act === "catalog") activateSubtab("docs", "sources");
    }
  }, true);

  // Sync #batch trigger inside setup panel with the main #batch button if present
  document.addEventListener("DOMContentLoaded", () => {
    Object.entries(GROUPS).forEach(([groupName, group]) => {
      activateSubtab(groupName, group.defaultTab);
    });
    syncActivePageAttr();

    // Observe hidden attribute changes on .page-view to keep body[data-active-page] up to date
    const observer = new MutationObserver(syncActivePageAttr);
    document.querySelectorAll(".page-view").forEach(page => {
      observer.observe(page, { attributes: true, attributeFilter: ["hidden"] });
    });

    // If user clicks a saved historical run or enters custom query via Enter, stay responsive
    const customQuery = document.getElementById("customQuery");
    if (customQuery) {
      customQuery.addEventListener("focus", () => activateSubtab("review", "single"));
    }

    // Keep secondary batch button in setup panel synced with main #batch button
    const mainBatch = document.getElementById("batch");
    const setupBatch = document.getElementById("batchSetupTrigger");
    if (mainBatch && setupBatch) {
      const syncBatch = () => {
        setupBatch.textContent = mainBatch.textContent;
        setupBatch.disabled = mainBatch.disabled;
      };
      syncBatch();
      const batchObs = new MutationObserver(syncBatch);
      batchObs.observe(mainBatch, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
      setupBatch.addEventListener("click", () => mainBatch.click());
    }
  });
})();
