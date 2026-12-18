// PawPledge single-page app shell + hash router.
import { store } from "./store.js";
import { closeModal, toast } from "./ui.js";
import { refreshChrome } from "./chrome.js";
import { loadDemo } from "./data.js";
import { renderBoost } from "./views/boost.js";
import { renderSpotlight } from "./views/spotlight.js";
import { renderStudio } from "./views/studio.js";
import { renderPlus } from "./views/plus.js";
import { renderMethod } from "./views/method.js";

const ROUTES = {
  boost: { render: renderBoost, title: "PawPledge — Turn boops into bowls" },
  spotlight: { render: renderSpotlight, title: "Rescue Spotlight — PawPledge" },
  studio: { render: renderStudio, title: "Shelter Studio — PawPledge" },
  plus: { render: renderPlus, title: "Plus & Sponsors — PawPledge" },
  method: { render: renderMethod, title: "Method & costs — PawPledge" },
};

const viewEl = document.getElementById("view");
let renderToken = 0;

async function route() {
  const raw = location.hash.replace(/^#\/?/, "");
  const name = ROUTES[raw] ? raw : "boost";
  document.querySelectorAll(".nav a[data-route]").forEach((a) => {
    a.classList.toggle("active", a.dataset.route === name);
  });
  document.getElementById("nav")?.classList.remove("open");
  document.getElementById("menuBtn")?.setAttribute("aria-expanded", "false");
  document.title = ROUTES[name].title;
  const token = ++renderToken;
  viewEl.innerHTML = `<div class="analyzing"><span class="spinner"></span> Loading PawPledge…</div>`;
  try {
    await loadDemo();
    if (token !== renderToken) return;
    viewEl.innerHTML = "";
    await ROUTES[name].render(viewEl);
    if (token === renderToken) refreshChrome();
  } catch (e) {
    console.error(e);
    if (token === renderToken) {
      viewEl.innerHTML = `<div class="card"><h2>Something went wrong</h2><p class="muted">${String(e.message || e)}</p><p><a class="btn btn-primary btn-small" href="#/boost">Reload PawPledge</a></p></div>`;
    }
  }
}

store.load();
loadDemo();
refreshChrome();

window.addEventListener("hashchange", () => {
  window.scrollTo(0, 0);
  route();
});

document.getElementById("menuBtn")?.addEventListener("click", (e) => {
  const nav = document.getElementById("nav");
  const open = nav.classList.toggle("open");
  e.currentTarget.setAttribute("aria-expanded", String(open));
});

document.getElementById("streakChip")?.addEventListener("click", () => {
  if (location.hash !== "#/spotlight") location.hash = "#/spotlight";
  else toast(store.state.user.streak ? `🔥 ${store.state.user.streak}-day boop streak — keep it going!` : "Boop a pet to start your streak.");
});

document.getElementById("resetDemo")?.addEventListener("click", () => {
  store.reset();
  refreshChrome();
  toast("Demo data reset. Boops, sandbox payments and plans are back to defaults.");
  route();
});

document.getElementById("modalClose")?.addEventListener("click", closeModal);
document.getElementById("modal")?.addEventListener("click", (e) => {
  if (e.target.id === "modal") closeModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeModal();
});

if (!location.hash) location.hash = "#/boost";
route();
