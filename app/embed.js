/* PawPledge embed widget — drop this on a PetFinder.my pet page:
 *   <div data-pawpledge-pet="PET_ID"></div>
 *   <script src="https://furqan-y-khan.github.io/pawpledge/embed.js" defer></script>
 * In production this component would be self-hosted on PetFinder.my's CDN and would read the live listing
 * from the page (never scraping); the demo links out to the PawPledge app with a sample rescue card.
 */
(function () {
  var scriptEl = document.currentScript || document.querySelector('script[src*="embed.js"]');
  var BASE = scriptEl ? scriptEl.src.replace(/embed\.js(\?.*)?$/, "") : "https://furqan-y-khan.github.io/pawpledge/";
  var mounts = document.querySelectorAll("[data-pawpledge-pet]");
  if (!mounts.length) return;

  function styleOnce() {
    if (document.getElementById("pawpledge-embed-style")) return;
    var s = document.createElement("style");
    s.id = "pawpledge-embed-style";
    s.textContent = [
      ".pawpledge-widget{border:1px solid rgba(22,38,31,.12);border-radius:20px;padding:16px 18px;background:linear-gradient(160deg,#eefaf3,#fff);font-family:Inter,system-ui,sans-serif;color:#16261f;max-width:460px;box-shadow:0 14px 30px -22px rgba(15,60,44,.5)}",
      ".pawpledge-widget .pp-row{display:flex;align-items:center;justify-content:space-between;gap:10px}",
      ".pawpledge-widget .pp-brand{display:flex;align-items:center;gap:8px;font-weight:800;font-family:'Baloo 2','Trebuchet MS',sans-serif;font-size:1.05rem}",
      ".pawpledge-widget .pp-brand em{font-style:normal;color:#ff6b4a}",
      ".pawpledge-widget .pp-pill{background:#e3f2e9;color:#0d4c33;font-size:.7rem;font-weight:700;padding:3px 9px;border-radius:999px}",
      ".pawpledge-widget p{margin:8px 0 12px;font-size:.85rem;color:#3f5549;line-height:1.5}",
      ".pawpledge-widget a.pp-btn{display:inline-flex;align-items:center;gap:6px;background:#156b4a;color:#fff;text-decoration:none;font-weight:700;font-size:.84rem;padding:9px 15px;border-radius:999px}",
      ".pawpledge-widget .pp-score{font-family:'Baloo 2','Trebuchet MS',sans-serif;font-weight:800;font-size:1.6rem;color:#e6532f}",
      ".pawpledge-widget .pp-foot{margin-top:8px;font-size:.68rem;color:#71837a}",
    ].join("");
    document.head.appendChild(s);
  }

  styleOnce();
  var dataPromise = null;
  function getData() {
    if (!dataPromise) {
      dataPromise = fetch(BASE + "data/demo_pets.json")
        .then(function (r) { return r.ok ? r.json() : { pets: [] }; })
        .catch(function () { return { pets: [] }; });
    }
    return dataPromise;
  }

  mounts.forEach(function (mount) {
    var petId = mount.getAttribute("data-pawpledge-pet") || "";
    var box = document.createElement("div");
    box.className = "pawpledge-widget";
    box.innerHTML =
      '<div class="pp-row"><div class="pp-brand">🐾 Paw<em>Pledge</em></div><span class="pp-pill">on-device AI</span></div>' +
      '<p>Get this pet\u2019s <strong>PawReport</strong>, a shareable PawCard, and a free daily boop that unlocks sponsor ringgit \u2014 all in your browser.</p>' +
      '<div class="pp-row"><a class="pp-btn" href="' + BASE + '#/boost">Score a pet photo \u2192</a>' +
      '<a class="pp-btn" style="background:#ff6b4a" href="' + BASE + '#/spotlight">Meet the rescue spotlight \u2192</a></div>' +
      '<div class="pp-foot">Demo component \u00b7 payments and sponsor pools are simulated \u00b7 no live PetFinder.my data is read.</div>';
    mount.appendChild(box);
    if (petId) getData().then(function (data) {
      var pet = (data.pets || []).filter(function (p) { return p.id === petId; })[0];
      if (!pet) return;
      box.innerHTML =
        '<div class="pp-row"><div class="pp-brand">🐾 Paw<em>Pledge</em></div><span class="pp-pill">PawScore ' + Math.round(pet.pawScore) + '</span></div>' +
        '<p><strong>' + pet.name.replace(/[<>&]/g, "") + '</strong> \u00b7 ' + pet.species + ' \u00b7 ' + (pet.shelter || "") +
        '<br>' + (pet.blurb || "") + '</p>' +
        '<div class="pp-row"><span class="pp-score">' + Math.round(pet.pawScore) + '<span style="font-size:.8rem;color:#71837a">/100</span></span>' +
        '<a class="pp-btn" href="' + BASE + '#/spotlight">Boop ' + pet.name.replace(/[<>&]/g, "") + ' \u2192</a></div>' +
        '<div class="pp-foot">Self-contained static widget \u00b7 inference runs in the browser \u00b7 demo data from the PetFinder starter dataset.</div>';
    });
  });
})();
