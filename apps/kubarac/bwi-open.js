/* Bwiyando AI: "Open in Kubara" on a .kubara file in the chat loads it with the editor's own Open. */
(async () => {
  const q = new URLSearchParams(location.search), id = q.get('file'), input = document.getElementById('fileInput');
  if (!/^[0-9a-f]{32}$/.test(id || '') || !input) return;
  const r = await fetch('/api/files/' + id);
  if (!r.ok) return;
  const box = new DataTransfer();
  box.items.add(new File([await r.blob()], q.get('name') || 'design.kubara'));
  input.files = box.files;
  input.dispatchEvent(new Event('change'));
})();
