const unsaved = new Set();   // forms with typing that wasn't saved
let lastTyped = null;        // the field to go back to on "Stay and save"
function watchesTyping(form) {
  // Only forms that save something; sign in and sign out don't count
  return form.method.toLowerCase() === "post" && !/^\/(login|logout)$/.test(new URL(form.action).pathname);
}

function whatChanged() {
  // Words like "the payment for ORD-1812", taken from the form's address
  const path = new URL([...unsaved][0].action).pathname;
  const id = path.match(/\b[A-Z]{1,3}-\d+\b/);
  const parts = { payment: "the payment for ", rider: "the rider for ", status: "the status of ",
                  quantity: "the quantity on ", reorder: "the reorder level for " };
  if (!id) return "You typed something here but didn't save it.";
  return `You changed ${parts[path.split("/").pop()] || ""}${id[0]} but didn't save it.`;
}

function makeLeaveBox() {
  // The box itself: built once, opened with showModal (Esc = stay)
  const box = document.createElement("dialog");
  box.className = "leave-box";
  box.setAttribute("aria-labelledby", "leave-title");
  box.innerHTML = `
    <p id="leave-title" class="leave-title">Leave without saving?</p>
    <p class="leave-text"></p>
    <div class="leave-actions">
      <button type="button" class="btn white" data-leave>Leave anyway</button>
      <button type="button" class="btn primary" data-stay>Stay and save</button>
    </div>`;
  document.body.append(box);
  return box;
}

function setupLeave() {
  const box = makeLeaveBox();
  let goTo = null;

  document.addEventListener("input", e => {
    const form = e.target.form;
    if (form && watchesTyping(form)) { unsaved.add(form); lastTyped = e.target; }
  });
  document.addEventListener("submit", e => unsaved.delete(e.target));
  document.addEventListener("reset", e => unsaved.delete(e.target));      // "Cancel" buttons

  // typing put back after a refused save is still not saved
  const refused = document.getElementById("field-error");
  if (refused) {
    const action = JSON.parse(refused.textContent).action;
    const form = [...document.forms].find(f => new URL(f.action).pathname === action);
    if (form) unsaved.add(form);
  }

  document.addEventListener("click", e => {
    const a = e.target.closest("a[href]");
    if (!unsaved.size || !isPageLink(a, e)) return;                 // isPageLink is in busy.js
    if (unsaved.has(a.closest("form"))) { unsaved.delete(a.closest("form")); return; }   // its own Cancel link
    e.preventDefault();
    goTo = a.href;
    box.querySelector(".leave-text").textContent = whatChanged();
    box.showModal();
  }, true);                                                          // runs before the loading bar starts

  box.querySelector("[data-leave]").addEventListener("click", () => { unsaved.clear(); location.href = goTo; });
  box.querySelector("[data-stay]").addEventListener("click", () => stayAndSave(box));
  window.addEventListener("beforeunload", e => { if (unsaved.size) e.preventDefault(); });   // closing the tab: browser's own box
}

function stayAndSave(box) {
  // Close the box, reopen the form and save it (if something is missing, the browser points at it)
  box.close();
  if (!lastTyped) return;
  setTimeout(() => {                                   // after the click is done, so popups don't close again
    for (let d = lastTyped.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
    lastTyped.focus();
    lastTyped.form.requestSubmit();
  });
}

document.addEventListener("DOMContentLoaded", setupLeave);