// Small progressive enhancements (the site works without JavaScript).
document.addEventListener("DOMContentLoaded", () => {
  // auto-hide success messages
  document.querySelectorAll(".alert-success.auto-dismiss").forEach((el) => {
    setTimeout(() => bootstrap.Alert.getOrCreateInstance(el).close(), 4500);
  });
});

// Symptom checker: search, selected list, and a submit button that is ready only when something is chosen
const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
function localDigits(n) {
  return document.documentElement.lang === "bn" ? String(n).replace(/\d/g, (d) => BN_DIGITS[d]) : String(n);
}
function initSymptomChecker() {
  const form = document.getElementById("checker-form");
  const search = document.getElementById("symptom-search");
  const items = document.querySelectorAll("#all-symptoms .symptom-toggle");
  const freeText = document.getElementById("free-text");
  const list = document.getElementById("selected-list");
  const empty = document.getElementById("selected-empty");
  const buttons = [document.getElementById("check-btn"), document.getElementById("check-btn-m")];
  const hint = document.getElementById("check-hint");

  const update = () => {
    const chosen = new Map();
    document.querySelectorAll('input[name="symptoms"]:checked').forEach((cb) => chosen.set(cb.value, cb.dataset.label));
    const ready = chosen.size > 0 || (freeText && freeText.value.trim().length > 2);
    ["selected-count", "selected-count-m"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.textContent = localDigits(chosen.size);
    });
    list.querySelectorAll(".tag").forEach((t) => t.remove());
    chosen.forEach((label) => {
      const tag = document.createElement("span");
      tag.className = "tag tag-brand";
      tag.textContent = label;
      list.appendChild(tag);
    });
    if (empty) empty.style.display = chosen.size ? "none" : "";
    buttons.forEach((b) => { if (b) b.disabled = !ready; });
    if (hint) hint.style.display = ready ? "none" : "";
  };

  if (search) {
    search.addEventListener("input", () => {
      const q = search.value.trim().toLowerCase();
      items.forEach((el) => { el.style.display = !q || el.dataset.search.includes(q) ? "" : "none"; });
    });
  }
  document.querySelectorAll('input[name="symptoms"]').forEach((cb) => {
    cb.addEventListener("change", () => {
      // the same symptom can appear in "common" and in "all": keep both in step
      document.querySelectorAll(`input[name="symptoms"][value="${cb.value}"]`).forEach((o) => (o.checked = cb.checked));
      update();
    });
  });
  if (freeText) freeText.addEventListener("input", update);
  if (form) form.addEventListener("submit", (e) => {
    if (buttons[0] && buttons[0].disabled) { e.preventDefault(); alertBox(window.TEXT.chooseSymptom); }
  });
  update();
}

function alertBox(text) {
  const wrap = document.querySelector(".messages-wrap .container") || document.body;
  const div = document.createElement("div");
  div.className = "alert alert-warning alert-dismissible fade show mt-3";
  div.innerHTML = `${text}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
  wrap.prepend(div);
}

// Chat: scroll to bottom & clear input after send
function chatScroll() {
  const log = document.getElementById("chat-log");
  if (log) log.scrollTop = log.scrollHeight;
}
document.addEventListener("htmx:afterSwap", (e) => {
  if (e.detail.target.id === "chat-log") {
    chatScroll();
    const input = document.getElementById("chat-message");
    if (input) { input.value = ""; input.focus(); }
  }
});
document.addEventListener("htmx:beforeRequest", (e) => {
  const form = e.detail.elt;
  if (form.id === "chat-form") {
    const input = document.getElementById("chat-message");
    const log = document.getElementById("chat-log");
    if (input && input.value.trim() && log) {
      const div = document.createElement("div");
      div.className = "msg msg-user pending-user";
      div.textContent = input.value.trim();
      log.appendChild(div);
      chatScroll();
    }
  }
});
document.addEventListener("htmx:afterRequest", () => {
  document.querySelectorAll(".pending-user").forEach((el) => el.remove());
});
function askSuggestion(text) {
  const input = document.getElementById("chat-message");
  input.value = text;
  htmx.trigger("#chat-form", "submit");
}

// Share browser location through a location form (fills hidden lat/lng and submits)
function shareLocation(form, btn) {
  if (!navigator.geolocation) { alertBox(window.TEXT.noLocation); return; }
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> ' + window.TEXT.finding;
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      form.lat.value = pos.coords.latitude.toFixed(5);
      form.lng.value = pos.coords.longitude.toFixed(5);
      form.submit();
    },
    () => { btn.disabled = false; btn.textContent = window.TEXT.useLocation; alertBox(window.TEXT.noLocation); },
    { timeout: 10000 }
  );
}
