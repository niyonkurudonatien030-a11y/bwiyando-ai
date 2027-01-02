/* Kubara Logic Lab (since v0.4, restyled v0.15, design-system pass v0.16).
   Everything here is Boolean algebra the tests also check; nothing is invented.

   v0.16 changed three things, and no behaviour:
   -- the truth-table region is a live region that says why it is empty, and it reports into #srStatus;
   -- the gate / input-count / output-label controls got real names (they were `<label>`-wrapped text
      that a screen reader narrated as "Logic function combobox" with no value pattern);
   -- the SVG-free colour literals went: this file painted nothing, but logic-lab.css carried a
      private :root palette and `color-scheme:dark`, which made the light theme impossible. */
const $ = (id) => document.getElementById(id);
let rows = [];

const OUTPUT = /^[A-Za-z_][A-Za-z0-9_]{0,7}$/;          // the label is sanitized before it is used

function evaluate(gate, bits) {
  const [a, b, c] = bits;
  switch (gate) {
    case "AND": return bits.every(Boolean) ? 1 : 0;
    case "OR": return bits.some(Boolean) ? 1 : 0;
    case "NAND": return bits.every(Boolean) ? 0 : 1;
    case "NOR": return bits.some(Boolean) ? 0 : 1;
    case "XOR": return bits.reduce((x, y) => x ^ y, 0);
    case "XNOR": return bits.reduce((x, y) => x ^ y, 0) ^ 1;
    case "NOT": return a ? 0 : 1;
    case "BUFFER": return a;
    default: throw Error("Unsupported gate: " + gate);
  }
}

function columnNames(n) { return ["A", "B", "C"].slice(0, n); }

function generate() {
  const gate = $("gate").value;
  const n = (gate === "NOT" || gate === "BUFFER") ? 1 : Number($("inputs").value);
  const names = columnNames(n);
  const raw = $("outLabel").value.trim();
  const out = raw.replace(/[^A-Za-z0-9_]/g, "").slice(0, 8) || "Y";
  if (!OUTPUT.test(out)) $("outLabel").setAttribute("aria-invalid", "true");
  else $("outLabel").removeAttribute("aria-invalid");
  rows = Array.from({ length: 2 ** n }, (_, i) => {
    const bits = Array.from({ length: n }, (_, j) => (i >> (n - j - 1)) & 1);
    return [...bits, evaluate(gate, bits)];
  });
  const table = $("truthTable");
  table.querySelector("thead").innerHTML =
    `<tr>${[...names, out].map(x => `<th scope="col">${x}</th>`).join("")}</tr>`;
  table.querySelector("tbody").innerHTML = rows.map(r =>
    `<tr>${r.map((v, i) => `<td${i === r.length - 1 ? ' class="y"' : ""}>${v}</td>`).join("")}</tr>`).join("");
  $("description").textContent = `${out} = ${gate}(${names.join(", ")})`;
  $("rowsCount").textContent = `${rows.length} states`;
  $("inputs").disabled = n === 1 && ["NOT", "BUFFER"].includes(gate);
  $("srStatus").textContent = `${out} equals ${gate} of ${names.join(" and ")}: `
    + `truth table generated with ${rows.length} rows, `
    + `output high in ${rows.filter(r => r[r.length - 1]).length} of them.`;
}

function csv() {
  if (!rows.length) generate();
  const heads = Array.from({ length: rows[0].length - 1 }, (_, i) => columnNames(rows[0].length - 1)[i]);
  heads.push(($("outLabel").value.trim() || "Y").replace(/[^A-Za-z0-9_]/g, "").slice(0, 8) || "Y");
  const content = [heads.join(","), ...rows.map(r => r.join(","))].join("\n");
  const a = document.createElement("a");
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
  a.href = url; a.download = `kubara-${$("gate").value.toLowerCase()}-truth-table.csv`; a.click();
  URL.revokeObjectURL(url);
  $("srStatus").textContent = "CSV export started: " + a.download;
}

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("generate").addEventListener("click", generate);
    $("gate").addEventListener("change", generate);
    $("inputs").addEventListener("change", generate);
    $("outLabel").addEventListener("input", generate);
    $("download").addEventListener("click", csv);
    generate();
  });
} else if (typeof document !== "undefined" && document.getElementById("generate")) {
  // the module is also imported by the Node test harness, which has no DOMContentLoaded
  generate();
}
