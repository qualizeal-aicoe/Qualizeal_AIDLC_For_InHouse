/* The Studio guide: theme, the sections menu on a phone, copy buttons, tabs that stay on the reader's choice,
   the headings of this page, and search. Nothing here talks to another server. */
(function () {
  "use strict";
  var root = document.documentElement;
  var base = root.getAttribute("data-root") || "";
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { /* a viewer without storage still works */ } }
  };

  // Light or dark
  var themeBtn = document.querySelector(".theme");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      store.set("qz-theme", next);
    });
  }

  // The sections, on a phone
  var menu = document.querySelector(".menu");
  var side = document.getElementById("side");
  function closeNav() { document.body.classList.remove("nav-open"); if (menu) menu.setAttribute("aria-expanded", "false"); }
  if (menu && side) {
    menu.addEventListener("click", function () {
      var open = !document.body.classList.contains("nav-open");
      document.body.classList.toggle("nav-open", open);
      menu.setAttribute("aria-expanded", String(open));
      if (open) { var cur = side.querySelector('[aria-current="page"]'); if (cur) cur.scrollIntoView({ block: "center" }); }
    });
    document.addEventListener("click", function (e) {
      if (document.body.classList.contains("nav-open") && !side.contains(e.target) && !menu.contains(e.target)) closeNav();
    });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeNav(); });
  }

  // Copy buttons and a language label on every code block
  function addCopy(box, getText) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "copy"; b.textContent = "Copy";
    b.addEventListener("click", function () {
      var text = getText();
      var done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1600); };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done, function () { b.textContent = "Select and copy"; });
      } else {
        var t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select();
        try { document.execCommand("copy"); done(); } catch (e) { b.textContent = "Select and copy"; }
        t.remove();
      }
    });
    box.appendChild(b);
  }
  document.querySelectorAll(".highlight").forEach(function (box) {
    var code = box.querySelector("code");
    if (!code) return;
    var lang = (code.className.match(/language-([\w-]+)/) || [])[1];
    var names = { powershell: "PowerShell", ps1: "PowerShell", sh: "Shell", bash: "Shell", console: "Shell", text: "", python: "Python",
      json: "JSON", toml: "TOML", yaml: "YAML", typescript: "TypeScript", javascript: "JavaScript", cmd: "Command Prompt", batch: "Command Prompt" };
    if (lang && names[lang] !== "") box.setAttribute("data-lang", names[lang] || lang);
    addCopy(box, function () { return code.innerText.replace(/\n$/, ""); });
  });

  // Tabs: picking Windows (say) in one set picks it in every set, on every page, until the reader picks again
  function pickTab(label) {
    document.querySelectorAll(".tabbed-set").forEach(function (set) {
      set.querySelectorAll(".tabbed-labels > label").forEach(function (l) {
        if (l.textContent.trim() === label) { var input = document.getElementById(l.htmlFor); if (input) input.checked = true; }
      });
    });
  }
  document.querySelectorAll(".tabbed-labels > label").forEach(function (l) {
    l.addEventListener("click", function () {
      var label = l.textContent.trim();
      store.set("qz-tab", label);
      var top = l.getBoundingClientRect().top;
      setTimeout(function () { pickTab(label); window.scrollBy(0, l.getBoundingClientRect().top - top); }, 0);
    });
  });
  var saved = store.get("qz-tab");
  if (saved) pickTab(saved);
  else if (/Win/.test(navigator.platform || navigator.userAgent)) pickTab("Windows");
  else if (/Mac/.test(navigator.platform || navigator.userAgent)) pickTab("macOS");

  // This page's headings: mark the one being read
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".toc a"));
  if (tocLinks.length && "IntersectionObserver" in window) {
    var byId = {};
    tocLinks.forEach(function (a) { byId[decodeURIComponent(a.hash.slice(1))] = a; });
    var visible = {};
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { visible[e.target.id] = e.isIntersecting; });
      var first = tocLinks.find(function (a) { return visible[decodeURIComponent(a.hash.slice(1))]; });
      if (first) { tocLinks.forEach(function (a) { a.classList.toggle("here", a === first); }); }
    }, { rootMargin: "-70px 0px -60% 0px" });
    Object.keys(byId).forEach(function (id) { var h = document.getElementById(id); if (h) obs.observe(h); });
  }

  // Search: the index is a script file, so it also works when the guide is opened from disk
  var q = document.getElementById("q");
  var hits = document.getElementById("hits");
  if (!q || !hits) return;
  var loading = false, sel = -1;
  function load(then) {
    if (window.QZ_INDEX) { then(); return; }
    if (loading) return;
    loading = true;
    var s = document.createElement("script");
    s.src = base + "assets/search-index.js";
    s.onload = function () { loading = false; then(); };
    s.onerror = function () { loading = false; hits.hidden = false; hits.innerHTML = '<div class="none">Search could not load.</div>'; };
    document.head.appendChild(s);
  }
  function esc(t) { return t.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fold(t) { return t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function snippet(text, terms) {
    var low = fold(text), at = -1;
    terms.forEach(function (t) { var i = low.indexOf(t); if (i >= 0 && (at < 0 || i < at)) at = i; });
    var start = Math.max(0, at - 60), part = text.slice(start, start + 180);
    var out = esc(part);
    terms.forEach(function (t) {
      if (t.length < 2) return;
      out = out.replace(new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>");
    });
    return (start ? "… " : "") + out + (start + 180 < text.length ? " …" : "");
  }
  function run() {
    var terms = fold(q.value).split(/[^a-z0-9-]+/).filter(function (t) { return t.length > 1; });
    sel = -1;
    if (!terms.length) { hits.hidden = true; hits.innerHTML = ""; return; }
    var scored = [];
    window.QZ_INDEX.forEach(function (e) {
      var t = fold(e.t), s = fold(e.s || ""), x = fold(e.x), score = 0;
      for (var i = 0; i < terms.length; i++) {
        var w = terms[i], part = 0;
        if (t.indexOf(w) >= 0) part += 6;
        if (s.indexOf(w) >= 0) part += 4;
        var n = x.split(w).length - 1;
        if (n) part += Math.min(n, 5);
        if (!part) return;
        score += part;
      }
      if (s && s.indexOf(terms.join(" ")) >= 0) score += 8;
      scored.push([score, e]);
    });
    scored.sort(function (a, b) { return b[0] - a[0]; });
    var top = scored.slice(0, 12);
    hits.hidden = false;
    if (!top.length) { hits.innerHTML = '<div class="none">Nothing matches. Try fewer words, or a command name such as <code>doctor</code>.</div>'; return; }
    hits.innerHTML = top.map(function (r, i) {
      var e = r[1];
      return '<a role="option" id="hit' + i + '" href="' + base + e.u + '"><b>' + esc(e.s ? e.t + " · " + e.s : e.t) + "</b><small>" + snippet(e.x, terms) + "</small></a>";
    }).join("");
  }
  function move(d) {
    var items = hits.querySelectorAll("a");
    if (!items.length) return;
    sel = (sel + d + items.length) % items.length;
    items.forEach(function (a, i) { a.setAttribute("aria-selected", String(i === sel)); });
    items[sel].scrollIntoView({ block: "nearest" });
  }
  var timer;
  q.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(function () { load(run); }, 80); });
  q.addEventListener("focus", function () { load(function () { if (q.value) run(); }); });
  q.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Enter") { var a = hits.querySelectorAll("a")[sel < 0 ? 0 : sel]; if (a) { e.preventDefault(); location.href = a.href; } }
    else if (e.key === "Escape") { hits.hidden = true; q.blur(); }
  });
  document.addEventListener("keydown", function (e) {
    var tag = (document.activeElement && document.activeElement.tagName) || "";
    if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(tag)) { e.preventDefault(); q.focus(); q.select(); }
  });
  document.addEventListener("click", function (e) { if (!hits.contains(e.target) && e.target !== q) hits.hidden = true; });
})();
