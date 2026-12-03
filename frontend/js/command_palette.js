/** ⌘K command palette for the canvas shell.
 *
 * Owns only the overlay UI and fuzzy filtering; callers supply the command
 * list (built lazily so it reflects the current document) and run actions.
 */

const escapeHtml = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function score(cmd, q) {
  if (!q) return 1;
  const hay = `${cmd.label} ${cmd.detail || ""} ${cmd.keywords || ""} ${cmd.group}`.toLowerCase();
  const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
  let total = 0;
  for (const t of terms) {
    const i = hay.indexOf(t);
    if (i < 0) return 0;
    total += cmd.label.toLowerCase().includes(t) ? 3 : 1;
    if (i === 0) total += 1;
  }
  return total;
}

export function initCommandPalette({ getCommands, onRun }) {
  const root = document.createElement("div");
  root.className = "cs-palette-root";
  root.hidden = true;
  root.innerHTML = `
    <div class="cs-palette-scrim"></div>
    <div class="cs-palette" role="dialog" aria-modal="true" aria-label="命令面板">
      <div class="cs-palette-input">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>
        <input type="text" placeholder="搜索处理步骤、工具或命令" aria-label="搜索命令" aria-controls="cs-palette-list" autocomplete="off" spellcheck="false" />
        <kbd>esc</kbd>
      </div>
      <div id="cs-palette-list" class="cs-palette-list" role="listbox"></div>
    </div>`;
  document.body.appendChild(root);

  const input = root.querySelector("input");
  const list = root.querySelector(".cs-palette-list");
  let all = [];
  let items = [];
  let active = 0;
  let lastFocus = null;

  function render() {
    const q = input.value.trim();
    items = all
      .map((c, i) => ({ c, s: score(c, q), i }))
      .filter((x) => x.s > 0)
      .sort((a, b) => (q ? b.s - a.s || a.i - b.i : a.i - b.i))
      .map((x) => x.c)
      .slice(0, 80);
    active = Math.min(active, Math.max(0, items.length - 1));
    if (!items.length) {
      list.innerHTML = `<div class="cs-palette-empty">没有匹配“${escapeHtml(q)}”的命令。试试“拉伸”“降噪”或“叠加”。</div>`;
      return;
    }
    let group = "";
    list.innerHTML = items
      .map((c, i) => {
        const head = !q && c.group !== group ? `<div class="cs-palette-group">${escapeHtml((group = c.group))}</div>` : "";
        return `${head}<div class="cs-palette-item${i === active ? " active" : ""}" role="option" id="cs-pi-${i}" aria-selected="${i === active}" data-i="${i}">
          <span class="cs-pi-label">${escapeHtml(c.label)}</span><span class="cs-pi-detail">${escapeHtml(c.detail || (q ? c.group : ""))}</span>${c.key ? `<kbd>${escapeHtml(c.key)}</kbd>` : ""}</div>`;
      })
      .join("");
    input.setAttribute("aria-activedescendant", `cs-pi-${active}`);
    list.querySelector(".cs-palette-item.active")?.scrollIntoView({ block: "nearest" });
  }

  function open() {
    if (!root.hidden) return;
    lastFocus = document.activeElement;
    all = getCommands();
    input.value = "";
    active = 0;
    root.hidden = false;
    render();
    input.focus();
  }

  function close() {
    if (root.hidden) return;
    root.hidden = true;
    lastFocus?.focus?.();
  }

  function run(cmd) {
    close();
    if (cmd) onRun(cmd);
  }

  input.addEventListener("input", () => {
    active = 0;
    render();
  });
  input.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "ArrowDown") {
      active = Math.min(items.length - 1, active + 1);
      render();
      e.preventDefault();
    } else if (e.key === "ArrowUp") {
      active = Math.max(0, active - 1);
      render();
      e.preventDefault();
    } else if (e.key === "Enter") {
      run(items[active]);
      e.preventDefault();
    } else if (e.key === "Escape") {
      close();
      e.preventDefault();
    }
    e.stopPropagation();
  });
  list.addEventListener("click", (e) => {
    const el = e.target.closest(".cs-palette-item");
    if (el) run(items[Number(el.dataset.i)]);
  });
  root.querySelector(".cs-palette-scrim").addEventListener("click", close);

  return { open, close, isOpen: () => !root.hidden };
}
