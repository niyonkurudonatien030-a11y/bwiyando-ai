/* Kubara Model Library -- the catalogue the engine actually ships, straight from
   models/component-catalog.json.  v0.16: this screen used to do its own fetch + its own
   "cards.textContent = e.message" error path; the request now goes through ui-core.js like every
   other lab (timeout, typed ApiError) and a failure is written into the region as a stated empty
   state instead of replacing it with a bare string.  Re-render used to throw away focus, so a
   keyboard user typing in the search box lost the caret after the first character; that is
   restored, and the count is a live region. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : null;
const $ = (id) => document.getElementById(id);
let catalog;
let items = [];

const statusLabel = (s) => ({
  native: "Native primitive",
  "included-model": "SPICE model card included",
  "model-card-available-pin-symbol-needed": "Model card included; symbol/pins needed",
  placeholder: "Placeholder only",
  "logic-lab-only": "Logic Lab only"
}[s] || s);

function filtered() {
  if (!catalog) return [];
  const q = $("search").value.toLowerCase(), f = $("family").value;
  return catalog.families.filter(x => !f || x.id === f)
    .flatMap(x => x.items.map(i => ({ ...i, family: x.name })))
    .filter(i => (`${i.id} ${i.name} ${i.notes} ${(i.pins || []).join(' ')}`).toLowerCase().includes(q));
}

function render() {
  const focus = document.activeElement;
  const keepId = focus && focus.id ? focus.id : null;
  const keepValue = focus && "value" in focus ? focus.value : null;
  const keepSelStart = focus && typeof focus.selectionStart === "number" ? focus.selectionStart : null;

  items = filtered();
  const root = $("cards");
  root.replaceChildren();
  $("count").textContent = items.length === 1 ? "1 component" : `${items.length} components`;
  if (!items.length) {                                    // a stated empty state, never a blank grid
    const none = document.createElement("p");
    none.className = "empty";
    none.textContent = catalog
      ? `No component matches “${$("search").value.trim() || "this filter"}”`
        + ($("family").value ? ` in family ${$("family").value}` : "") + "."
      : "The catalogue is still loading.";
    root.append(none);
  }
  items.forEach(i => {
    const card = document.createElement("article");
    card.className = "model-card kx-card";
    const h = document.createElement("h3"); h.textContent = i.name;
    const code = document.createElement("code"); code.textContent = i.id;
    const badge = document.createElement("span");
    badge.className = "status " + i.status; badge.textContent = statusLabel(i.status);
    const p = document.createElement("p"); p.textContent = i.notes;
    const pins = document.createElement("div");
    pins.className = "pins"; pins.textContent = "Pins: " + (i.pins || []).join(" · ");
    card.append(h, code, document.createElement("br"), badge, p, pins);
    if (i.model) {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = "Copy model name";
      b.setAttribute("aria-label", `Copy model name (${i.id})`);
      b.onclick = async () => {
        try {
          await navigator.clipboard.writeText(i.model);
          $("count").textContent = `${i.id}: model name ${i.model} copied`;
        } catch (err) { b.textContent = "Model name: " + i.model; }   // no clipboard: say the name
      };
      card.append(b);
    }
    root.append(card);
  });
  if (keepId && $(keepId)) {                              // typing in the filter must not lose focus
    $(keepId).focus();
    if (keepValue !== null) $(keepId).value = keepValue;
    if (keepSelStart !== null && "setSelectionRange" in $(keepId)) {
      try { $(keepId).setSelectionRange(keepSelStart, keepSelStart); } catch (err) { /* type=number */ }
    }
  }
}

const getCatalogue = () => K
  ? K.getJSON("models/component-catalog.json")
  : fetch("models/component-catalog.json").then(r => {
      if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });

async function boot() {
  if (K) K.setBusy(["cards", "count"], true);
  $("search").oninput = render;               // bound before the await: a fast typist is not locked out
  $("family").onchange = render;
  try {
    catalog = await getCatalogue();
    if (!catalog || !Array.isArray(catalog.families)) throw new Error("the catalogue has no families");
    catalog.families.forEach(f => $("family").add(new Option(f.name, f.id)));
  } catch (err) {
    const message = (err && err.message) ? err.message : String(err);
    $("count").textContent = "catalogue unavailable";
    $("cards").innerHTML = '<p class="empty">Could not load models/component-catalog.json: '
      + (K ? K.esc(message) : message.replace(/[<>&"']/g, ""))
      + " — this screen is served by the Kubara API (uvicorn backend.main:app).</p>";
    console.error("model catalogue failed: " + message);        // once
    return;
  } finally { if (K) K.setBusy(["cards", "count"], false); }
  render();
}
if (typeof document !== "undefined" && document.getElementById("search")) boot();
