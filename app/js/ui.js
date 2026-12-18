// Small DOM + formatting helpers used across PawPledge views.

export function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

export function rm(n, digits = 2) {
  const v = Number(n || 0);
  return `RM ${v.toLocaleString("en-MY", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function pct(n, digits = 0) {
  return `${(Number(n || 0) * 100).toFixed(digits)}%`;
}

export function localDayKey(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function yesterdayKey() {
  const d = new Date();
  d.setDate(d.getDate() - 1);
  return localDayKey(d);
}

export function dayOfYearKey(date = new Date()) {
  const start = new Date(date.getFullYear(), 0, 0);
  const diff = date - start;
  return `${date.getFullYear()}-${Math.floor(diff / 86400000)}`;
}

let toastTimer = null;
export function toast(message, ms = 2600) {
  const node = document.getElementById("toast");
  if (!node) return;
  node.textContent = message;
  node.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove("show"), ms);
}

export function openModal(html) {
  const backdrop = document.getElementById("modal");
  const body = document.getElementById("modalBody");
  if (!backdrop || !body) return;
  body.innerHTML = html;
  backdrop.hidden = false;
  document.body.style.overflow = "hidden";
  const focusable = body.querySelector("button, input, select, a");
  if (focusable) setTimeout(() => focusable.focus(), 30);
}

export function closeModal() {
  const backdrop = document.getElementById("modal");
  if (!backdrop) return;
  backdrop.hidden = true;
  document.body.style.overflow = "";
}

export function randomId(prefix = "id") {
  return `${prefix}-${Math.random().toString(36).slice(2, 9)}${Date.now().toString(36)}`;
}

export function niceDate(ts = Date.now()) {
  return new Date(ts).toLocaleString("en-MY", {
    day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
  });
}

export function escapeAttr(value) {
  return esc(value).replace(/`/g, "&#96;");
}
