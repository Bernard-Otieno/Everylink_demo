// Loading bar on every page change, and "Saving…" buttons so nothing is saved twice.

function makeBar() {
  // One thin lime bar across the top of the page, hidden until needed
  const bar = document.createElement("div");
  bar.className = "load-bar";
  bar.hidden = true;
  document.body.prepend(bar);
  return bar;
}

function startBar(bar) {
  // Only show it if the wait is longer than a blink, so fast pages don't flicker
  clearTimeout(bar.timer);
  bar.timer = setTimeout(() => { bar.hidden = false; }, 150);
}

function stopBar(bar) {
  clearTimeout(bar.timer);
  bar.hidden = true;
}

function isPageLink(a, e) {
  // A normal click that opens another page here (not a new tab, a download, or a jump on this page)
  if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return false;
  if (a.target === "_blank" || a.hasAttribute("download")) return false;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin || url.pathname.endsWith(".csv")) return false;
  return !(url.pathname === location.pathname && url.search === location.search && url.hash);
}

function markBusy(form, button) {
  // The button says "Saving…" (or its own data-busy words) and can't be pressed again
  form.dataset.sending = "1";
  if (!button) return;
  button.classList.add("busy");
  button.setAttribute("aria-disabled", "true");
  const words = button.dataset.busy || "Saving…";
  if (button.textContent.trim()) {                     // icon-only buttons keep their icon
    button.dataset.label = button.innerHTML;
    button.textContent = words;
  }
}

function clearBusy() {
  // Back button can show the old page from memory: make its buttons work again
  document.querySelectorAll("form[data-sending]").forEach(f => delete f.dataset.sending);
  document.querySelectorAll(".busy").forEach(b => {
    b.classList.remove("busy");
    b.removeAttribute("aria-disabled");
    if (b.dataset.label) { b.innerHTML = b.dataset.label; delete b.dataset.label; }
  });
}

function setupBusy() {
  const bar = makeBar();

  document.addEventListener("click", e => {
    if (isPageLink(e.target.closest("a[href]"), e)) startBar(bar);
  });

  document.addEventListener("submit", e => {
    const form = e.target;
    if (form.dataset.sending) { e.preventDefault(); return; }   // second press: ignore it
    startBar(bar);
    if (form.method.toLowerCase() === "post") markBusy(form, e.submitter);
  });

  window.addEventListener("pageshow", () => { stopBar(bar); clearBusy(); });
}

document.addEventListener("DOMContentLoaded", setupBusy);