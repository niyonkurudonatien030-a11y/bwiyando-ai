/* The first screen, files from this device, and files from the chat. */
"use strict";
function home() {
  clear(); Object.assign(F, { ed: null, src: null, dirty: false, name: "" }); bar.hidden = $("name").hidden = $("save").hidden = true; document.title = "Inyandiko";
  const row = (t, about, f) => el("li", {}, el("button", { type: "button", onclick: guard(f) }, el("b", { textContent: t }), el("span", { textContent: about })));
  page.append(el("div", { className: "start" }, el("h1", { textContent: "Your documents" }), el("p", { textContent: "Files stay with you: this tool keeps no copy. Save your work before you close it." }), el("ul", {},
    row("Open a file", "Word, Excel, PowerPoint, PDF, CSV or text", () => $("file").click()),
    row("New document", "Write, and save as Word or PDF", () => show(null, "docx", openDoc({ html: "<p><br></p>", ext: "docx" })) || page.querySelector(".paper").focus()),
    row("New table", "Calculate, and save as Excel or CSV", () => show(null, "xlsx", openSheet({ sheets: [{ name: "Sheet1", cells: {}, widths: {}, merged: [] }], looks: [], ext: "xlsx" }))),
    row("New text", "Plain text or notes", () => show(null, "txt", openText({ text: "", ext: "txt" })) || page.querySelector(".raw").focus()))));
}
$("home").onclick = () => { if (safe()) home(); };
$("open").onclick = () => $("file").click();
$("file").onchange = guard(async (e) => { const f = e.target.files[0]; e.target.value = ""; if (f && safe()) await openFile(f); });
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", guard(async (e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f && safe()) await openFile(f); }));
home();
{ const q = new URLSearchParams(location.search); if (q.get("file")) guard(openFile)({ id: q.get("file"), name: q.get("name") || "file.txt" }); }
