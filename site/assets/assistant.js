/* The assistant's window: a round button at the bottom right that opens a small conversation.
   What it knows and how it finds it are in assistant-core.js and assistant-kb.js, loaded the first time it is opened.
   Everything a person types is shown as text, never as HTML, and nothing they type leaves the page. */
(function () {
  "use strict";
  var root = document.documentElement.dataset.root || "", bot = null, loading = null, KEY = "qz-ask";
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function load(src) {
    return new Promise(function (ok, bad) { var s = el("script"); s.src = root + src; s.onload = ok; s.onerror = bad; document.head.appendChild(s); });
  }
  function ready() {
    if (bot) return Promise.resolve(bot);
    loading = loading || Promise.all([load("assets/assistant-core.js"), load("assets/assistant-kb.js")]).then(function () {
      bot = window.QZAssistant.create(window.QZ_KB); return bot;
    });
    return loading;
  }
  function recall() { try { return JSON.parse(sessionStorage.getItem(KEY)) || {}; } catch (e) { return {}; } }
  function keep(state) { try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* private mode: the talk just is not kept */ } }

  var state = recall();
  state.log = state.log || [];

  var open = el("button", "qz-ask");
  open.type = "button";
  open.setAttribute("aria-label", "Ask the guide's assistant");
  open.setAttribute("aria-expanded", "false");
  open.setAttribute("aria-controls", "qz-chat");
  var mark = el("img"); mark.src = root + "assets/mark.png"; mark.alt = ""; mark.width = 34; mark.height = 30;
  open.appendChild(mark);

  var box = el("section", "qz-chat"); box.id = "qz-chat"; box.hidden = true;
  box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "The guide's assistant");
  var head = el("header");
  var who = el("div", "who");
  var face = el("img"); face.src = root + "assets/mark.png"; face.alt = ""; face.width = 26; face.height = 23;
  var names = el("div");
  names.appendChild(el("strong", null, "AI-DLC assistant"));
  names.appendChild(el("span", null, "Answers from this guide. It searches; it does not guess."));
  who.appendChild(face); who.appendChild(names);
  var shut = el("button", "shut"); shut.type = "button"; shut.setAttribute("aria-label", "Close the assistant");
  head.appendChild(who); head.appendChild(shut);
  var log = el("div", "log"); log.setAttribute("aria-live", "polite");
  var form = el("form");
  var input = el("input"); input.type = "text"; input.placeholder = "Ask about the Studio"; input.autocomplete = "off";
  input.setAttribute("aria-label", "Your question"); input.maxLength = 300;
  var send = el("button", "send", "Ask"); send.type = "submit";
  form.appendChild(input); form.appendChild(send);
  box.appendChild(head); box.appendChild(log); box.appendChild(form);

  function chips(list) {
    var row = el("div", "chips");
    (list || []).forEach(function (c) {
      var b = el("button", null, c); b.type = "button";
      b.addEventListener("click", function () { put(c); });
      row.appendChild(b);
    });
    return row;
  }
  function draw(entry) {
    var m = el("div", "msg " + (entry.me ? "me" : "it"));
    if (entry.me) { m.textContent = entry.me; log.appendChild(m); return; }
    var a = entry.a;
    if (a.kind !== "answer") {
      m.appendChild(el("p", null, a.text));
      if (a.claude) m.appendChild(handOver(a.claude));
      log.appendChild(m);
      if (a.kind !== "thanks" && a.kind !== "bye") log.appendChild(chips(a.chips));
      return;
    }
    m.appendChild(el("small", null, a.where));
    m.appendChild(el("h3", null, a.title));
    var list = null;
    a.blocks.forEach(function (b) {
      if (b[0] === "li") { if (!list) { list = el("ul"); m.appendChild(list); } list.appendChild(el("li", null, b[1])); return; }
      list = null;
      if (b[0] === "code") {
        if (b[2]) m.appendChild(el("small", "os", b[2] + (/windows|macos|linux/i.test(b[2]) ? " (the page has the others)" : "")));
        m.appendChild(el("pre", null, b[1]));
      } else m.appendChild(el("p", null, b[1]));
    });
    var go = el("a", "go", a.link.label); go.href = root + a.link.u; m.appendChild(go);
    if (a.related && a.related.length) {
      var more = el("div", "more"); more.appendChild(el("span", null, "Also in the guide"));
      a.related.forEach(function (r) { var l = el("a", null, r.label); l.href = root + r.u; more.appendChild(l); });
      m.appendChild(more);
    }
    log.appendChild(m);
    if (a.chips && a.chips.length) log.appendChild(chips(a.chips));
  }
  function handOver(question) {                            // a question the guide cannot answer, made ready to paste into Claude
    var guide = new URL(root || "./", location.href).href;
    var text = "/qz-aidlc:qz-help ask " + question + "\n\n(If that command is not available here, answer as a mentor on the QualiZeal AI-DLC Studio " +
      "from its guide at " + guide + ": name the pages you used, and say plainly what the Studio does not cover.)";
    var wrap = el("div", "to-claude"), b = el("button", "hand", "Copy the question for Claude"); b.type = "button";
    b.addEventListener("click", function () {
      var done = function () { b.textContent = "Copied. Paste it into Claude"; };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () { pre.hidden = false; });
      else pre.hidden = false;
    });
    var pre = el("pre", null, text); pre.hidden = true;
    wrap.appendChild(b); wrap.appendChild(pre);
    return wrap;
  }
  function redraw() {
    log.textContent = "";
    if (!state.log.length) {
      var hi = el("div", "msg it");
      hi.appendChild(el("p", null, "Hello. Ask me anything about the QualiZeal AI-DLC Studio: setting it up in Claude, how a run works, or which command fits your work."));
      log.appendChild(hi);
      log.appendChild(chips(["How do I set it up?", "What is AI-DLC?", "What is a gate?", "Which command for a Jira story?", "Is my code sent anywhere?"]));
    }
    state.log.forEach(draw);
    log.scrollTop = log.scrollHeight;
  }
  function put(text) {
    text = String(text || "").trim().slice(0, 300);
    if (!text) return;
    state.log.push({ me: text });
    input.value = "";
    redraw();
    ready().then(function (b) {
      state.log.push({ a: b.ask(text) });
      state.log = state.log.slice(-14);
      keep(state); redraw();
      var msgs = log.querySelectorAll(".msg.me");
      if (msgs.length) log.scrollTop = msgs[msgs.length - 1].offsetTop - 12;
    }, function () {
      state.log.push({ a: { kind: "unclear", text: "I could not load the guide's index. Check the connection and ask again.", chips: [] } });
      redraw();
    });
  }
  function show(yes, quiet) {
    box.hidden = !yes;
    open.setAttribute("aria-expanded", yes ? "true" : "false");
    open.classList.toggle("on", yes);
    state.open = yes; keep(state);
    if (yes) { redraw(); ready(); if (!quiet) input.focus(); } else if (!quiet) open.focus();
  }
  open.addEventListener("click", function () { show(box.hidden); });
  shut.addEventListener("click", function () { show(false); });
  form.addEventListener("submit", function (e) { e.preventDefault(); put(input.value); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !box.hidden) show(false); });
  document.addEventListener("click", function (e) {      // a button anywhere on a page can open it: <button data-ask="a question">
    var t = e.target.closest ? e.target.closest("[data-ask]") : null;
    if (!t) return;
    e.preventDefault(); show(true);
    if (t.dataset.ask) put(t.dataset.ask);
  });
  open.setAttribute("data-tip", "Ask me about AI-DLC");
  document.body.appendChild(box);
  document.body.appendChild(open);
  if (state.open) show(true, true);
  else if (!state.met) {                                  // a first visit: the button says what it is for, for a few seconds
    open.classList.add("new");
    setTimeout(function () { open.classList.remove("new"); }, 7000);
    state.met = 1; keep(state);
  }
})();
