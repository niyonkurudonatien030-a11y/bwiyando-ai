/* kubara-ui.js -- the behaviour half of the shared shell (v0.15 stage 2).
 *
 * One file, loaded by all ten screens, owns four things that used to be written differently on every
 * page: the theme, the navigation folding, the collapsible side panels, and the version string.
 *
 * It is a classic script (not a module) because six screens still load plain scripts and the shell
 * has to be in place before their own code queries the DOM.  No page is required to use every
 * feature: anything absent is simply skipped.
 */
(function (global) {
  "use strict";

  /* ONE version for the whole product.  tests/test_v15_ui.py fails if this stops matching
     package.json / kubara.core.version.version(), which is what the four drifting strings in v0.14
     (footer 0.9.0, README 0.10.0, PCB Lab "v0.12", EM Lab "v0.14") needed. */
  var VERSION = "0.15.0";

  var THEME_KEY = "kubara-theme";
  var PHONE = "(max-width: 900px)";

  function root() { return (typeof document !== "undefined" && document.documentElement) || null; }
  function isPhone() { return global.matchMedia && global.matchMedia(PHONE).matches; }

  /* ------------------------------------------------------------------ theme */
  function preferredTheme() {
    var stored = null;
    try { stored = global.localStorage.getItem(THEME_KEY); } catch (err) { stored = null; }
    if (stored === "light" || stored === "dark") return stored;
    if (global.matchMedia && global.matchMedia("(prefers-color-scheme: light)").matches) return "light";
    return "dark";                                     // the historical look stays the default
  }

  function applyTheme(name) {
    if (!root()) return name;                             // a stub DOM (Node harnesses) gets nothing
    root().setAttribute("data-kx-theme", name);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", name === "light" ? "#f2f5f8" : "#0b1421");
    var btn = document.getElementById("kxThemeToggle");
    if (btn) {
      btn.textContent = name === "light" ? "Dark theme" : "Light theme";
      btn.setAttribute("aria-label",
        "Switch to the " + (name === "light" ? "dark" : "light") + " theme");
      btn.setAttribute("aria-pressed", String(name === "light"));
    }
    if (global.CustomEvent && global.dispatchEvent) {
      global.dispatchEvent(new CustomEvent("kubara:theme", { detail: { theme: name } }));
    }
    return name;
  }

  function setTheme(name) {
    try { global.localStorage.setItem(THEME_KEY, name); } catch (err) { /* private mode: session only */ }
    return applyTheme(name);
  }

  /* -------------------------------------------------------------- navigation */
  /* The canonical header markup is written by scripts/build_ui_shell.py and is identical on all ten
     pages.  This only decides whether the links are shown inline or folded behind one button, which
     is the difference between a wrapping header and a page 443 px wider than the phone. */
  function wireNav() {
    if (!root() || typeof document.querySelectorAll !== "function") return;
    var nav = document.getElementById("kxNav");
    var toggle = document.getElementById("kxNavToggle");
    if (!nav || !toggle) return;
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("kx-open");
      toggle.setAttribute("aria-expanded", String(open));
    });
    function layout() {
      var collapsed = isPhone();
      root().classList.toggle("kx-nav-collapsed", collapsed);
      if (!collapsed) nav.classList.remove("kx-open");
      toggle.setAttribute("aria-expanded", "false");
      toggle.hidden = !collapsed;
    }
    layout();
    if (global.matchMedia) {
      var mq = global.matchMedia(PHONE);
      if (mq.addEventListener) mq.addEventListener("change", layout);
      else if (mq.addListener) mq.addListener(layout);
    }
    global.addEventListener("resize", layout);
  }

  /* -------------------------------------------------------- side panels */
  /* A panel opt-in is `data-kx-panel`; `data-kx-collapse="phone"` starts it folded on a phone so the
     canvas gets the whole width, and the state is remembered per page and panel. */
  function panelKey(el) {
    return "kubara:panel:" + (location.pathname.split("/").pop() || "index") + ":" +
           (el.id || el.getAttribute("data-kx-panel") || "panel");
  }

  function wirePanels() {
    if (!root()) return;
    Array.prototype.forEach.call(document.querySelectorAll("[data-kx-panel]"), function (panel, index) {
      if (panel.querySelector(":scope > .kx-panel-head")) return;
      if (!panel.id) panel.id = "kxPanel" + (index + 1);
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "kx-collapse";
      btn.setAttribute("aria-controls", panel.id);
      btn.setAttribute("aria-expanded", "true");

      var head = document.createElement("div");
      head.className = "kx-panel-head";
      // Reuse the panel's own heading instead of inventing a second title: pages (and the tests that
      // read their text) expect exactly one heading per panel.
      var heading = panel.querySelector(":scope > h1, :scope > h2, :scope > h3,"
                                        + " :scope > .panel-title, :scope > .panel-head,"
                                        + " :scope > header > h1, :scope > header > h2");
      if (heading) {
        heading.id = heading.id || (panel.id + "-label");
        head.appendChild(heading);
      } else {
        var title = document.createElement("span");
        title.className = "kx-panel-title";
        title.id = panel.id + "-label";
        title.textContent = panel.getAttribute("data-kx-panel") || "panel";
        head.appendChild(title);
      }
      panel.setAttribute("aria-labelledby", head.firstChild.id);
      head.appendChild(btn);
      panel.insertBefore(head, panel.firstChild);

      var remembered = null;
      try { remembered = global.localStorage.getItem(panelKey(panel)); } catch (err) { remembered = null; }
      var startClosed = remembered !== null ? remembered === "closed"
                      : (panel.getAttribute("data-kx-collapse") === "phone" && isPhone());
      setClosed(panel, btn, startClosed);
      btn.addEventListener("click", function () {
        var closed = panel.getAttribute("data-kx-collapsed") !== "true";
        setClosed(panel, btn, closed);
        try { global.localStorage.setItem(panelKey(panel), closed ? "closed" : "open"); }
        catch (err) { /* private mode: this session only */ }
      });
    });
  }

  function setClosed(panel, btn, closed) {
    panel.setAttribute("data-kx-collapsed", closed ? "true" : "false");
    btn.setAttribute("aria-expanded", closed ? "false" : "true");
    btn.title = closed ? "Expand " + panel.id : "Collapse " + panel.id;
  }

  /* ------------------------------------------------------ wide content */
  /* A table or a <pre> wider than the viewport makes the whole page scroll sideways, which is the
     bug this stage exists to remove.  Putting the content in a scroller keeps the table a table --
     `table{display:block}` would "fix" the overflow by destroying the layout. */
  function wrapWide() {
    if (!root()) return;
    Array.prototype.forEach.call(document.querySelectorAll("table, pre, .kx-nowrap"), function (el) {
      var holder = el.parentElement;
      if (!holder || holder.classList.contains("kx-scroll")) return;
      if (getComputedStyle(el).overflowX === "auto" || getComputedStyle(holder).overflowX === "auto")
        return;                                       // the page already scrolls it deliberately
      var box = document.createElement("div");
      box.className = "kx-scroll";
      holder.insertBefore(box, el);
      box.appendChild(el);
    });
  }

  /* ------------------------------------------------------------- version */
  /* Only one place holds the literal; every visible copy is written from here. */
  function stampVersion() {
    if (!root()) return;
    Array.prototype.forEach.call(document.querySelectorAll("[data-kx-version]"), function (el) {
      el.textContent = el.getAttribute("data-kx-version-prefix")
        ? "v" + VERSION : VERSION;
    });
    var footer = document.getElementById("appVersion");
    if (footer) footer.textContent = "v" + VERSION;
    Array.prototype.forEach.call(document.querySelectorAll("[data-kx-release-note]"), function (el) {
      el.textContent = String(el.getAttribute("data-kx-release-note") || "")
        .replace(/{VERSION}/g, VERSION);
    });
  }

  /* --------------------------------------------------------------- boot */
  /* This file is loaded by a browser and by Node harnesses (tests/test_v10_fixes.py,
     tests/test_v11.py execute the shipped screens against a stub document).  A shell that throws
     where the DOM is a mock would turn a passing screen test into an unrelated crash, so the whole
     boot is skipped when the document is not a real one -- KubaraUI still exports, it just does
     nothing to a page it cannot paint. */
  function supported() {
    return typeof document !== "undefined" && !!document.documentElement
      && typeof document.querySelectorAll === "function";
  }

  function boot() {
    if (!supported()) return;
    applyTheme(preferredTheme());
    var toggle = document.getElementById("kxThemeToggle");
    if (toggle) {
      toggle.addEventListener("click", function () {
        setTheme(root().getAttribute("data-kx-theme") === "light" ? "dark" : "light");
      });
    }
    wireNav();
    wrapWide();
    wirePanels();
    stampVersion();
    if (isPhone()) root().classList.add("kx-nav-collapsed");
  }

  if (supported() && document.readyState === "loading" && document.addEventListener) {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  global.KubaraUI = {
    version: VERSION,
    theme: function () { return root().getAttribute("data-kx-theme") || "dark"; },
    setTheme: setTheme,
    refreshPanels: wirePanels,
    stampVersion: stampVersion
  };
})(typeof window !== "undefined" ? window : globalThis);
