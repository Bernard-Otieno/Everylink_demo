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
    i.addEventListener("change", () => i.form.submit()));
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
});
