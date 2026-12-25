// Small progressive enhancements (the site works without JavaScript).
document.addEventListener("DOMContentLoaded", () => {
  initPaymentChoice();
  initPasswordToggles();
  initDhakaArea();
  initWalletTabs();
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
  const groups = document.querySelectorAll("#all-symptoms .area-group");
  const tabs = document.querySelectorAll(".area-tab");
  const noMatch = document.getElementById("no-match");
  let area = "common";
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

  // Body-area tabs show one group at a time; typing in the search box looks through every group.
  const show = () => {
    const q = search ? search.value.trim().toLowerCase() : "";
    let shown = 0;
    groups.forEach((g) => {
      if (q) {
        if (g.dataset.area === "common") { g.hidden = true; return; }  // its symptoms also appear in their own area
        let n = 0;
        g.querySelectorAll(".tile").forEach((t) => { const hit = t.dataset.search.includes(q); t.hidden = !hit; n += hit; });
        g.hidden = n === 0;
        shown += n;
      } else {
        g.querySelectorAll(".tile").forEach((t) => { t.hidden = false; });
        g.hidden = !(area === "all" ? g.dataset.area !== "common" : g.dataset.area === area);
        shown += 1;
      }
    });
    if (noMatch) noMatch.hidden = shown > 0;
    tabs.forEach((t) => t.classList.toggle("is-active", !q && t.dataset.area === area));
  };
  tabs.forEach((t) => t.addEventListener("click", () => { area = t.dataset.area; if (search) search.value = ""; show(); }));
  if (search) search.addEventListener("input", show);
  show();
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
      if (form.district) form.district.value = "";  // GPS decides the district
      if (form.area) form.area.value = "";
      form.lat.value = pos.coords.latitude.toFixed(5);
      form.lng.value = pos.coords.longitude.toFixed(5);
      form.submit();
    },
    () => { btn.disabled = false; btn.textContent = window.TEXT.useLocation; alertBox(window.TEXT.noLocation); },
    { timeout: 10000 }
  );
}

// Checkout: show the box that matches the chosen payment method (cash or SSLCommerz).
function initPaymentChoice() {
  const select = document.getElementById("id_payment_method");
  if (!select) return;
  const update = () => document.querySelectorAll(".pay-info").forEach((box) => {
    box.hidden = box.dataset.method !== select.value;
  });
  select.addEventListener("change", update);
  update();
}

// Demo payment page: show card fields or mobile-banking fields for the chosen tab.
function initWalletTabs() {
  const radios = document.querySelectorAll('.wallet-tab input[name="wallet"]');
  if (!radios.length) return;
  const update = () => {
    const chosen = document.querySelector('.wallet-tab input[name="wallet"]:checked')?.value || "card";
    const group = chosen === "card" ? "card" : "mobile";
    document.querySelectorAll(".wallet-fields").forEach((f) => { f.hidden = f.dataset.wallet !== group; });
  };
  radios.forEach((r) => r.addEventListener("change", update));
  update();
}

// "Area in Dhaka" only makes sense when the district is Dhaka: hide it otherwise.
function initDhakaArea() {
  const pairs = [];
  document.querySelectorAll(".location-form").forEach((f) => {
    pairs.push([f.querySelector("[data-district]"), f.querySelector("[data-dhaka-only-wrap]")]);
  });
  const accountArea = document.querySelector("select[data-dhaka-only]");
  const accountDistrict = document.getElementById("id_district");
  if (accountArea && accountDistrict) pairs.push([accountDistrict, accountArea.closest(".mb-3") || accountArea.parentElement]);
  pairs.forEach(([district, wrap]) => {
    if (!district || !wrap) return;
    const update = () => { wrap.hidden = district.value !== "Dhaka"; };
    district.addEventListener("change", update);
    update();
  });
}

// "Show" button inside every password box, so people can check what they typed.
function initPasswordToggles(root) {
  const T = window.TEXT || {};
  (root || document).querySelectorAll('input[type="password"]').forEach((input) => {
    if (input.closest(".pw-wrap")) return;
    const wrap = document.createElement("div");
    wrap.className = "pw-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pw-toggle";
    btn.textContent = T.showPassword || "Show";
    btn.setAttribute("aria-label", T.showPasswordLabel || "Show password");
    btn.setAttribute("aria-pressed", "false");
    btn.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show ? (T.hidePassword || "Hide") : (T.showPassword || "Show");
      btn.setAttribute("aria-pressed", String(show));
      input.focus();
    });
    wrap.appendChild(btn);
  });
}

// Sign-up: tick the password rules as the person types.
function initPasswordRules(firstId, secondId) {
  const a = document.getElementById(firstId), b = document.getElementById(secondId);
  const list = document.getElementById("pw-rules");
  if (!a || !b || !list) return;
  const check = () => {
    const rules = { length: a.value.length >= 8, letters: a.value.length > 0 && !/^\d+$/.test(a.value),
                    match: a.value.length > 0 && a.value === b.value };
    list.querySelectorAll("li").forEach((li) => li.classList.toggle("ok", rules[li.dataset.rule]));
  };
  a.addEventListener("input", check);
  b.addEventListener("input", check);
  check();
}
