/* iOS / macOS-style spring-animated custom select popover.
   Progressively enhances every <select> while keeping native DOM value, options,
   disabled state, and change events 100% synced for existing app scripts. */
(() => {
  const CHECK_SVG =
    '<svg class="ios-select-check" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.2 4.2L19 7"/></svg>';
  const CHEVRON_SVG =
    '<svg class="ios-select-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';

  const instances = new Map();
  let openInst = null;

  // Single portal container on body so menus are never clipped by overflow:auto panels.
  let portal = null;
  function getPortal() {
    if (!portal) {
      portal = document.createElement("div");
      portal.className = "ios-select-portal";
      document.body.appendChild(portal);
    }
    return portal;
  }

  function closeAll(restoreFocus = false) {
    if (!openInst) return;
    const inst = openInst;
    openInst = null;
    inst.trigger.setAttribute("aria-expanded", "false");
    inst.wrapper.classList.remove("is-open");
    inst.menu.classList.remove("is-open");
    const menuEl = inst.menu;
    window.setTimeout(() => {
      if (!menuEl.classList.contains("is-open")) {
        menuEl.hidden = true;
      }
    }, 220);
    if (restoreFocus) inst.trigger.focus({ preventScroll: true });
  }

  function positionMenu(inst) {
    const rect = inst.trigger.getBoundingClientRect();
    const menu = inst.menu;
    const gap = 6;
    const minW = Math.max(rect.width, 190);
    const maxW = Math.min(window.innerWidth - 20, Math.max(minW, 340));
    menu.style.minWidth = minW + "px";
    menu.style.maxWidth = maxW + "px";

    // Measure height while hidden=false, opacity=0
    const menuH = Math.min(menu.scrollHeight || 260, 320);
    const spaceBelow = window.innerHeight - rect.bottom - gap - 12;
    const spaceAbove = rect.top - gap - 12;
    const openUp = spaceBelow < Math.min(menuH, 180) && spaceAbove > spaceBelow;

    menu.classList.toggle("is-up", openUp);
    const top = openUp
      ? Math.max(10, rect.top - gap - Math.min(menuH, spaceAbove))
      : Math.min(window.innerHeight - 10 - Math.min(menuH, spaceBelow), rect.bottom + gap);

    const actualW = Math.min(maxW, Math.max(minW, menu.offsetWidth || minW));
    let left = rect.left;
    if (left + actualW > window.innerWidth - 10) {
      left = Math.max(10, rect.right - actualW);
    }

    menu.style.top = Math.round(top) + "px";
    menu.style.left = Math.round(left) + "px";
    menu.style.maxHeight = Math.max(140, Math.min(320, openUp ? spaceAbove : spaceBelow)) + "px";
  }

  function buildMenuItems(inst) {
    const select = inst.select;
    const menu = inst.menu;
    menu.innerHTML = "";
    const list = document.createElement("div");
    list.className = "ios-select-list";
    list.setAttribute("role", "listbox");

    const addOption = (opt, parent) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ios-select-option";
      btn.setAttribute("role", "option");
      btn.dataset.value = opt.value;
      const isSelected = opt.value === select.value && opt.selected;
      btn.setAttribute("aria-selected", String(isSelected));
      if (isSelected) btn.classList.add("is-selected");
      if (opt.disabled) btn.disabled = true;

      const labelSpan = document.createElement("span");
      labelSpan.className = "ios-select-option-label";
      labelSpan.textContent = opt.textContent;
      btn.appendChild(labelSpan);

      const checkWrap = document.createElement("span");
      checkWrap.className = "ios-select-check-wrap";
      checkWrap.innerHTML = CHECK_SVG;
      btn.appendChild(checkWrap);

      btn.addEventListener("click", () => {
        if (opt.disabled) return;
        const changed = select.value !== opt.value;
        select.value = opt.value;
        syncTrigger(inst);
        closeAll(true);
        if (changed) {
          select.dispatchEvent(new Event("change", { bubbles: true }));
        }
      });
      parent.appendChild(btn);
    };

    let groupIndex = 0;
    for (const child of select.children) {
      if (child.tagName === "OPTGROUP") {
        if (groupIndex > 0) {
          const sep = document.createElement("div");
          sep.className = "ios-select-sep";
          sep.setAttribute("role", "separator");
          list.appendChild(sep);
        }
        const heading = document.createElement("div");
        heading.className = "ios-select-group-label";
        heading.textContent = child.label;
        list.appendChild(heading);
        for (const opt of child.children) {
          if (opt.tagName === "OPTION") addOption(opt, list);
        }
        groupIndex++;
      } else if (child.tagName === "OPTION") {
        addOption(child, list);
      }
    }
    menu.appendChild(list);
  }

  function syncTrigger(inst) {
    const select = inst.select;
    const selectedOpt = select.options[select.selectedIndex];
    inst.valueEl.textContent = selectedOpt ? selectedOpt.textContent : "";
    inst.trigger.disabled = select.disabled;
    inst.wrapper.classList.toggle("is-disabled", select.disabled);
    inst.wrapper.hidden = select.hidden;

    if (openInst === inst) {
      inst.menu.querySelectorAll(".ios-select-option").forEach(btn => {
        const sel = btn.dataset.value === select.value;
        btn.classList.toggle("is-selected", sel);
        btn.setAttribute("aria-selected", String(sel));
      });
    }
  }

  function openMenu(inst) {
    if (inst.select.disabled) return;
    if (openInst === inst) {
      closeAll(true);
      return;
    }
    closeAll(false);
    buildMenuItems(inst);
    const menu = inst.menu;
    menu.hidden = false;
    menu.classList.remove("is-open");
    positionMenu(inst);

    openInst = inst;
    inst.trigger.setAttribute("aria-expanded", "true");
    inst.wrapper.classList.add("is-open");

    requestAnimationFrame(() => {
      positionMenu(inst);
      menu.classList.add("is-open");
      const activeOpt = menu.querySelector(".ios-select-option.is-selected");
      if (activeOpt) activeOpt.scrollIntoView({ block: "nearest" });
    });
  }

  function moveFocus(inst, delta) {
    const opts = [...inst.menu.querySelectorAll(".ios-select-option:not(:disabled)")];
    if (!opts.length) return;
    const current = document.activeElement;
    let idx = opts.indexOf(current);
    if (idx === -1) {
      idx = opts.findIndex(o => o.classList.contains("is-selected"));
      if (idx === -1) idx = 0;
      else idx = (idx + delta + opts.length) % opts.length;
    } else {
      idx = (idx + delta + opts.length) % opts.length;
    }
    opts[idx].focus();
  }

  function enhanceSelect(select) {
    if (instances.has(select)) return;
    const wrapper = document.createElement("div");
    wrapper.className = "ios-select";
    if (select.id) wrapper.dataset.for = select.id;

    select.parentNode.insertBefore(wrapper, select);
    wrapper.appendChild(select);
    select.classList.add("ios-select-native");
    select.tabIndex = -1;

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "ios-select-trigger";
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    const ariaLabel = select.getAttribute("aria-label");
    if (ariaLabel) trigger.setAttribute("aria-label", ariaLabel);

    const valueEl = document.createElement("span");
    valueEl.className = "ios-select-value";
    trigger.appendChild(valueEl);
    trigger.insertAdjacentHTML("beforeend", CHEVRON_SVG);
    wrapper.appendChild(trigger);

    const menu = document.createElement("div");
    menu.className = "ios-select-menu";
    menu.hidden = true;
    getPortal().appendChild(menu);

    const inst = { select, wrapper, trigger, valueEl, menu };
    instances.set(select, inst);

    // Intercept programmatic .value = "..." writes on this <select> so trigger stays synced!
    const protoDesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
    if (protoDesc && protoDesc.get && protoDesc.set) {
      Object.defineProperty(select, "value", {
        configurable: true,
        get() { return protoDesc.get.call(this); },
        set(v) {
          protoDesc.set.call(this, v);
          syncTrigger(inst);
        },
      });
    }

    // Observe options / disabled / hidden mutations made by app.js or enterprise.js
    const obs = new MutationObserver(() => {
      syncTrigger(inst);
      if (openInst === inst) {
        buildMenuItems(inst);
        positionMenu(inst);
      }
    });
    obs.observe(select, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ["disabled", "hidden"],
    });

    select.addEventListener("change", () => syncTrigger(inst));

    trigger.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      openMenu(inst);
    });

    trigger.addEventListener("keydown", event => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp" || event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        if (openInst !== inst) openMenu(inst);
        else moveFocus(inst, event.key === "ArrowUp" ? -1 : 1);
      } else if (event.key === "Escape" && openInst === inst) {
        event.preventDefault();
        closeAll(true);
      }
    });

    menu.addEventListener("keydown", event => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        moveFocus(inst, 1);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        moveFocus(inst, -1);
      } else if (event.key === "Escape") {
        event.preventDefault();
        closeAll(true);
      } else if (event.key === "Tab") {
        closeAll(false);
      }
    });

    // Clicking the associated <label for="..."> opens/focuses the custom trigger
    if (select.id) {
      document.querySelectorAll(`label[for="${select.id}"]`).forEach(label => {
        label.addEventListener("click", event => {
          if (event.target.closest(".ios-select-trigger")) return;
          event.preventDefault();
          trigger.focus();
          openMenu(inst);
        });
      });
    }

    syncTrigger(inst);
  }

  document.addEventListener("click", event => {
    if (!openInst) return;
    if (openInst.menu.contains(event.target) || openInst.wrapper.contains(event.target)) return;
    closeAll(false);
  });

  window.addEventListener("resize", () => {
    if (openInst) positionMenu(openInst);
  });

  window.addEventListener("scroll", event => {
    if (!openInst) return;
    if (openInst.menu.contains(event.target)) return;
    positionMenu(openInst);
  }, true);

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("select").forEach(enhanceSelect);
  });
})();
