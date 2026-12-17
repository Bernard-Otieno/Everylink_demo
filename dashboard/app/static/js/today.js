// Small helpers for the Today's check page. The page still works without them.

function setupBars() {
  // Bars get their size from data-w / data-h (our security rules block inline styles in the HTML)
  document.querySelectorAll("[data-w]").forEach(el => { el.style.width = el.dataset.w + "%"; });
  document.querySelectorAll("[data-h]").forEach(el => { el.style.height = el.dataset.h + "px"; });
}

function setupMetricTabs() {
  // Delivered Sales / Margin / Orders: swap the big number and the chart line, no reload
  const tabs = [...document.querySelectorAll(".metric-tab")];
  tabs.forEach(tab => tab.addEventListener("click", () => {
    const key = tab.dataset.series;
    tabs.forEach(t => { t.classList.toggle("on", t === tab); t.setAttribute("aria-selected", t === tab); });
    document.querySelectorAll("[data-total]").forEach(el => el.classList.toggle("hidden", el.dataset.total !== key));
    document.querySelectorAll("g.series").forEach(el => el.classList.toggle("hidden", el.dataset.series !== key));
    document.getElementById("chart-tip")?.classList.add("hidden");
  }));
}

function setupChartTips() {
  // Hover (or tab to) a point on the sales chart to see that day's sales
  const chart = document.getElementById("sales-chart");
  const tip = document.getElementById("chart-tip");
  if (!chart || !tip) return;
  const show = dot => {
    const box = chart.getBoundingClientRect(), d = dot.getBoundingClientRect();
    tip.textContent = dot.dataset.day;
    const strong = document.createElement("strong");
    strong.textContent = dot.dataset.sales;
    tip.append(strong);
    tip.classList.remove("hidden");
    const half = tip.offsetWidth / 2, x = d.left - box.left + d.width / 2;
    tip.style.left = Math.min(Math.max(x, half), box.width - half) + "px";   // never past the card's edge
    tip.style.top = (d.top - box.top) + "px";
  };
  chart.querySelectorAll(".hit").forEach(dot => {
    dot.addEventListener("mouseenter", () => show(dot));
    dot.addEventListener("focus", () => show(dot));
    dot.addEventListener("mouseleave", () => tip.classList.add("hidden"));
    dot.addEventListener("blur", () => tip.classList.add("hidden"));
  });
}

// Start everything once the page has loaded
document.addEventListener("DOMContentLoaded", () => {
  setupSearch();
  setupDateJump();
  setupPopups();
  setupNewCustomer();
  setupAddItem();
  setupBars();
  setupChartTips();
});

function setupSearch() {
  // Typing in the search box hides rows that don't match
  const search = document.getElementById("row-search");
  const noMatch = document.getElementById("no-match");
  const rows = [...document.querySelectorAll("[data-search]")];  if (!search) return;

  const filter = () => {
    const q = search.value.trim().toLowerCase();
    let shown = 0;
    rows.forEach(r => {
      const hit = !q || r.dataset.search.includes(q);
      r.classList.toggle("hidden", !hit);
      if (hit) shown++;
    });
    if (noMatch) noMatch.classList.toggle("hidden", !(rows.length && shown === 0));
  };
  search.addEventListener("input", filter);

  document.querySelectorAll(".js-clear-search").forEach(b =>
    b.addEventListener("click", () => { search.value = ""; filter(); search.focus(); }));
}

function setupDateJump() {
  // Picking a date in the calendar opens that day straight away
  document.querySelectorAll(".js-autosubmit").forEach(i =>
    i.addEventListener("change", () => i.form.requestSubmit()));
}


function setupPopups() {
  // One popup open at a time; a click outside or Escape closes it
  const pops = [...document.querySelectorAll("details.pop")];

  pops.forEach(p => p.addEventListener("toggle", () => {
    if (p.open) pops.forEach(o => { if (o !== p) o.open = false; });
  }));

  document.addEventListener("click", e =>
    pops.forEach(p => { if (p.open && !p.contains(e.target)) p.open = false; }));

  document.addEventListener("keydown", e => {
    if (e.key === "Escape") pops.forEach(p => (p.open = false));
  });
}

function setupNewCustomer() {
  // "New customer's name" box only shows when "New customer…" is picked
  const cust = document.querySelector(".js-customer");
  const newName = document.querySelector(".js-new-customer");
  if (!cust || !newName) return;
  const sync = () => newName.classList.toggle("hidden", cust.value !== "");
  cust.addEventListener("change", sync);
  sync();
}

function setupAddItem() {
  // "+ Add another item" copies an empty item line
  const btn = document.querySelector(".js-add-item");
  const items = document.getElementById("items");
  if (!btn || !items) return;
  btn.addEventListener("click", () => {
    const row = items.querySelector(".item-row").cloneNode(true);
    row.querySelector("select").value = "";
    row.querySelector("select").required = false;
    row.querySelector("input").value = 1;
    items.appendChild(row);
  });
}

/* Orders page: "Cancel" undoes your typing (it is a reset button) and closes the panel. */
function setupOrderPanels() {
  document.querySelectorAll(".js-close-order").forEach((btn) => {
    btn.addEventListener("click", () => {
      const row = btn.closest("details");
      setTimeout(() => { if (row) row.open = false; }, 0);
    });
  });
}
/* Login page: the photos change every 6 seconds (fade + slow zoom is in the CSS). */
function setupLoginSlides() {
  const box = document.querySelector(".js-slides");
  if (!box) return;
  const slides = [...box.querySelectorAll(".slide")];
  const bars = [...box.querySelectorAll(".slide-bars i")];
  let i = 0;
    slides[0].classList.add("first");     // start the first photo's zoom as the page opens

  function show(n) {
    slides.forEach((s, k) => s.classList.toggle("on", k === n));
    bars.forEach((b, k) => {
      b.classList.remove("on");
      b.classList.toggle("done", k < n);
    });
    void bars[n].offsetWidth;          // restart the progress bar
    bars[n].classList.add("on");
  }
  setInterval(() => {
    if (document.hidden) return;       // don't run while the tab is in the background
    i = (i + 1) % slides.length;
    show(i);
  }, 6000);
}

/* Phones: the ☰ button slides the sidebar in; the shade, ✕, Esc or a menu link close it. */
function setupMenu() {
  const open = document.querySelector(".js-menu-open");
  if (!open) return;
  const shade = document.querySelector(".menu-shade");
  function setOpen(on) {
    document.body.classList.toggle("menu-open", on);
    open.setAttribute("aria-expanded", on ? "true" : "false");
    shade.hidden = !on;
  }
  open.addEventListener("click", () => setOpen(true));
  document.querySelectorAll(".js-menu-close, .sidebar .menu-item").forEach((el) =>
    el.addEventListener("click", () => setOpen(false)));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setOpen(false); });
}

/* ⓘ hints: hover, focus or tap a dot to see its text in a small bubble. */
function setupHints() {
  const dots = document.querySelectorAll(".hint-dot[data-hint]");
  if (!dots.length) return;
  const bubble = document.createElement("div");
  bubble.className = "hint-bubble";
  bubble.setAttribute("role", "tooltip");
  bubble.hidden = true;
  document.body.appendChild(bubble);
  let pinned = null;                                   // a dot opened by tapping stays open

  function show(dot) {
    bubble.textContent = dot.dataset.hint;
    bubble.hidden = false;
    const r = dot.getBoundingClientRect(), b = bubble.getBoundingClientRect();
    let left = r.left + r.width / 2 - b.width / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - b.width - 8));
    let top = r.top - b.height - 8;
    if (top < 8) top = r.bottom + 8;                   // no room above: show below
    bubble.style.left = left + "px";
    bubble.style.top = top + "px";
  }
  function hide() { if (!pinned) bubble.hidden = true; }

  dots.forEach((dot) => {
    dot.addEventListener("mouseenter", () => show(dot));
    dot.addEventListener("mouseleave", hide);
    dot.addEventListener("focus", () => show(dot));
    dot.addEventListener("blur", () => { pinned = null; hide(); });
    dot.addEventListener("click", (e) => {
      e.preventDefault(); e.stopPropagation();          // don't open or follow what the dot sits in
      if (pinned === dot) { pinned = null; bubble.hidden = true; return; }
      pinned = dot; show(dot);
    });
  });
  document.addEventListener("click", () => { pinned = null; bubble.hidden = true; });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { pinned = null; bubble.hidden = true; } });
  window.addEventListener("scroll", () => { pinned = null; bubble.hidden = true; }, { passive: true });
}

/* "What does this mean?": opens the side panel that explains every colour and badge on the page. */
function setupLegend() {
  const panel = document.getElementById("legend");
  if (!panel) return;
  const shade = document.querySelector(".guide-shade");
  function setOpen(on) {
    panel.hidden = !on;
    shade.hidden = !on;
    document.querySelectorAll(".help-menu").forEach((d) => d.removeAttribute("open"));
    if (on) panel.querySelector(".js-legend-close").focus();
  }
  document.querySelectorAll(".js-legend-open").forEach((b) => b.addEventListener("click", () => setOpen(true)));
  document.querySelectorAll(".js-legend-close").forEach((b) => b.addEventListener("click", () => setOpen(false)));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) setOpen(false); });
  panel.querySelectorAll(".js-tour-start").forEach((b) => b.addEventListener("click", () => setOpen(false)));
}

/* "Show me around": highlights the page's parts one by one (steps come from help_content.py). */
function setupTour() {
  const data = document.getElementById("tour-data");
  const starts = document.querySelectorAll(".js-tour-start");
  if (!data || !starts.length) return;
  const all = JSON.parse(data.textContent || "[]");
  const ring = document.createElement("div"), card = document.createElement("div");
  ring.className = "tour-ring"; card.className = "tour-card";
  card.setAttribute("role", "dialog"); card.setAttribute("aria-live", "polite");
  ring.hidden = card.hidden = true;
  document.body.append(ring, card);
  let steps = [], i = 0;

  const visible = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.right > 0 && r.left < window.innerWidth;
  };
  function targets() {                                 // only steps whose part is on screen for this person
    return all.map((s) => ({ ...s, el: document.querySelector(`[data-tour="${s.target}"]`) }))
              .filter((s) => s.el && visible(s.el));
  }
  function place() {
    const s = steps[i], r = s.el.getBoundingClientRect(), pad = 6;
    Object.assign(ring.style, { left: r.left - pad + "px", top: r.top - pad + "px",
                                width: r.width + pad * 2 + "px", height: r.height + pad * 2 + "px" });
    const c = card.getBoundingClientRect();
    let top = r.bottom + 14;
    if (top + c.height > window.innerHeight - 8) top = Math.max(8, r.top - c.height - 14);
    let left = Math.max(8, Math.min(r.left, window.innerWidth - c.width - 8));
    card.style.left = left + "px"; card.style.top = top + "px";
  }
  function show(n) {
    i = n;
    const s = steps[i];
    card.innerHTML = "";
    const count = document.createElement("p"); count.className = "tour-count"; count.textContent = `${i + 1} of ${steps.length}`;
    const title = document.createElement("p"); title.className = "tour-title"; title.textContent = s.title;
    const text = document.createElement("p"); text.className = "tour-text"; text.textContent = s.text;
    const nav = document.createElement("div"); nav.className = "tour-nav";
    const skip = Object.assign(document.createElement("button"), { type: "button", className: "link", textContent: "Close" });
    const back = Object.assign(document.createElement("button"), { type: "button", className: "btn white small", textContent: "Back" });
    const next = Object.assign(document.createElement("button"), { type: "button", className: "btn primary small",
                                                                   textContent: i === steps.length - 1 ? "Done" : "Next" });
    back.disabled = i === 0;
    skip.addEventListener("click", end);
    back.addEventListener("click", () => show(i - 1));
    next.addEventListener("click", () => (i === steps.length - 1 ? end() : show(i + 1)));
    nav.append(skip, back, next);
    card.append(count, title, text, nav);
    ring.hidden = card.hidden = false;
    s.el.scrollIntoView({ block: "center", behavior: "instant" });
    place();
    next.focus();
  }
  function end() { ring.hidden = card.hidden = true; steps = []; }
  function start() {
    document.querySelectorAll(".help-menu").forEach((d) => d.removeAttribute("open"));
    steps = targets();
    if (steps.length) show(0);
  }
  starts.forEach((b) => b.addEventListener("click", start));
  document.addEventListener("keydown", (e) => {
    if (!steps.length) return;
    if (e.key === "Escape") end();
    if (e.key === "ArrowRight" && i < steps.length - 1) show(i + 1);
    if (e.key === "ArrowLeft" && i > 0) show(i - 1);
  });
  window.addEventListener("resize", () => { if (steps.length) place(); });
  window.addEventListener("scroll", () => { if (steps.length) place(); }, { passive: true });
}


// Start everything once the page has loaded
document.addEventListener("DOMContentLoaded", () => {
  setupSearch();
  setupDateJump();
  setupPopups();
  setupNewCustomer();
  setupAddItem();
  setupBars();
  setupMetricTabs();
  setupChartTips();
  setupOrderPanels();
  setupLoginSlides();
  setupMenu();
  setupHints();
  setupLegend();
  setupTour();
});
