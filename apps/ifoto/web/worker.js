/* worker.js: slow work runs here, so the screen never freezes. */
importScripts('fx.js');
onmessage = (e) => {
  const { id, job, d, w, h, a, m } = e.data, im = { d: new Uint8ClampedArray(d), w, h };
  try {
    if (job === 'filter') { const o = FX.FIL[a.k].fn(im, a.p) || im; postMessage({ id, d: o.d.buffer }, [o.d.buffer]); }
    else if (job === 'fill') { FX.fillHole(im, new Uint8Array(m), (t) => postMessage({ id, t })); postMessage({ id, d: im.d.buffer }, [im.d.buffer]); }
    else if (job === 'subject') { const o = FX.subject(im.d, w, h, a.box); postMessage({ id, d: o.buffer }, [o.buffer]); }
  } catch (x) { postMessage({ id, error: String(x && x.message || x) }); }
};
