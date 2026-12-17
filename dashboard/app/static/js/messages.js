// "Not saved": the red message moves to the field that needs fixing, with buttons that fix it.

function readFieldError() {
  // The server puts the refused field in a small JSON block on the page
  const el = document.getElementById("field-error");
  return el ? JSON.parse(el.textContent) : null;
}

function putBackTyping(form, values) {
  // The page reloaded after the refusal: put back what was typed
  Object.entries(values).forEach(([name, value]) => {
    form.querySelectorAll(`[name="${name}"]:not([type=hidden]):not([type=password])`).forEach(i => {
      if (i.type === "radio" || i.type === "checkbox") i.checked = i.value === value;
      else i.value = value;
    });
  });
}

function findField(form, names) {
  // The first of the possible field names that is in this form
  for (const n of names) {
    const f = form.querySelector(`[name="${n}"]:not([type=hidden])`);
    if (f) return f;
  }
  return null;
}

function clearFieldError(field, box) {
  // Once the field is changed, the red outline and message go away
  (field.closest("fieldset") || field).classList.remove("field-bad");
  field.removeAttribute("aria-invalid");
  box.remove();
}


function fixButton(fix, field, form, box) {
  // A button under the message: open the other order, clear the code, or pick an option
  if (fix.href) {
    const a = document.createElement("a");
    a.className = "btn small white";
    a.href = fix.href;
    a.textContent = fix.label;
    return a;
  }
  const b = document.createElement("button");
  b.type = "button";
  b.className = "btn small white";
  b.textContent = fix.label;
  b.addEventListener("click", () => {
    if (fix.clear) field.value = "";
    if (fix.set) {
      const option = form.querySelector(`[name="${field.name}"][value="${fix.set}"]`);
      if (option) option.checked = true;
    }
    clearFieldError(field, box);
    field.focus();
  });
  return b;
}

function showAtField() {
  const err = readFieldError();
  if (!err) return;
  const form = [...document.forms].find(f => new URL(f.action).pathname === err.action);
  if (!form) return;                                   // no form here: the red message at the top stays
  putBackTyping(form, err.values);
  const field = findField(form, err.fields);
  if (!field) return;

  for (let d = field.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;

  const box = document.createElement("div");
  box.className = "field-msg";
  box.id = "field-msg";
  box.setAttribute("role", "alert");
  const p = document.createElement("p");
  p.textContent = err.message;
  box.append(p);
  if (err.fixes.length) {
    const row = document.createElement("div");
    row.className = "field-fixes";
    err.fixes.forEach(f => row.append(fixButton(f, field, form, box)));
    box.append(row);
  }

  const group = field.type === "radio" ? field.closest("fieldset") : null;
  (group || field.closest("label") || field).after(box);
  (group || field).classList.add("field-bad");
  field.setAttribute("aria-invalid", "true");
  field.setAttribute("aria-describedby", "field-msg");
  form.addEventListener("input", e => { if (e.target.name === field.name) clearFieldError(field, box); });

  document.querySelector(".banner[data-at-field]")?.setAttribute("hidden", "");
  box.scrollIntoView({ block: "center" });
  field.focus({ preventScroll: true });
}

document.addEventListener("DOMContentLoaded", showAtField);