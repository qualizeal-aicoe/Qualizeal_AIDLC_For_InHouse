/* The parts of the guide that move: the run on the home page that stops at each gate until the visitor answers, the
   lessons whose picture builds a step at a time, the video player with its list, the pictures of a run, and the home
   page's own section links. Each part is plain text and pictures until this script runs, and stays readable without it.
   Nothing here talks to another server. */
(function () {
  "use strict";
  var still = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function button(cls, text) { var b = el("button", cls, text); b.type = "button"; return b; }
  function each(list, fn) { Array.prototype.forEach.call(list, fn); }

  // The sections on the left keep their place from one page to the next
  var side = document.getElementById("side");
  try { var kept = sessionStorage.getItem("qz-side"); if (side && kept) side.scrollTop = +kept; } catch (e) { /* no storage: it starts at the top */ }
  window.addEventListener("pagehide", function () { try { if (side) sessionStorage.setItem("qz-side", String(side.scrollTop)); } catch (e) { /* as above */ } });

  // ---------------------------------------------------------------- the run
  each(document.querySelectorAll("[data-run]"), function (run) {
    var steps = [];
    each(run.querySelectorAll(".run-steps li"), function (li) {
      var b = li.querySelector("b"), s = li.querySelector("span");
      steps.push({ gate: li.getAttribute("data-kind") === "gate", title: b ? b.textContent : "", text: s ? s.textContent : "",
        facts: (li.getAttribute("data-facts") || "").split("|").filter(Boolean), act: li.getAttribute("data-do") || "Approve" });
    });
    if (!steps.length) return;
    var gates = steps.filter(function (s) { return s.gate; }).length, stages = steps.length - gates;
    var endLine = (run.querySelector(".run-end") || {}).textContent || "";
    run.classList.add("live");

    var top = el("div", "run-top"), again = button(null, "Start again");
    top.appendChild(el("span", null, run.getAttribute("data-label") || "A real run"));
    top.appendChild(again);
    var rail = el("ol", "rail"); rail.setAttribute("aria-hidden", "true");
    steps.forEach(function (s) { rail.appendChild(el("li", s.gate ? "g" : "a")); });
    var card = el("div", "run-card"), who = el("p", "who"), head = el("h3"), what = el("p", "what"), facts = el("ul", "facts"), act = el("div", "act");
    card.setAttribute("aria-live", "polite");
    [who, head, what, facts, act].forEach(function (n) { card.appendChild(n); });
    var tally = el("p", "tally");
    [top, rail, card, tally].forEach(function (n) { run.appendChild(n); });

    var at = -1, timer = null;
    function count(n) {
      var done = steps.slice(0, n), yours = done.filter(function (s) { return s.gate; }).length;
      tally.textContent = "";
      var a = el("span"), b = el("span");
      a.appendChild(document.createTextNode("Decided by you: ")); a.appendChild(el("b", null, yours + " of " + gates));
      b.appendChild(document.createTextNode("Stages done by Claude: ")); b.appendChild(el("b", null, (done.length - yours) + " of " + stages));
      tally.appendChild(a); tally.appendChild(b);
    }
    function mark(n) {
      each(rail.children, function (li, k) { li.classList.toggle("done", k < n); li.classList.toggle("now", k === n); });
    }
    function swap(kind) { card.className = "run-card " + kind; void card.offsetWidth; card.classList.add("swap"); }
    function show(n) {
      clearTimeout(timer); at = n;
      var s = steps[n];
      mark(n); swap(s.gate ? "gate" : "stage");
      who.textContent = s.gate ? "Your decision" : "Claude is working";
      head.textContent = s.title; what.textContent = s.text;
      facts.textContent = ""; s.facts.forEach(function (f) { facts.appendChild(el("li", null, f)); });
      act.textContent = "";
      if (s.gate) {
        var yes = button("approve", s.act);
        yes.addEventListener("click", next);
        act.appendChild(yes);
        act.appendChild(el("span", "hint", "Claude has stopped and is waiting for you."));
      } else {
        var skip = button("cont", "Next");
        skip.addEventListener("click", next);
        if (!still) {
          var ms = 2600 + s.text.length * 24, work = el("div", "work");
          work.appendChild(el("i")); work.style.setProperty("--t", ms + "ms");
          act.appendChild(work);
          requestAnimationFrame(function () { requestAnimationFrame(function () { work.classList.add("go"); }); });
          timer = setTimeout(next, ms);
        }
        act.appendChild(skip);
      }
      count(n);
    }
    function finish() {
      clearTimeout(timer); at = steps.length;
      mark(steps.length); swap("end");
      var cut = endLine.match(/^(.*?[.!?])\s+(.*)$/);
      who.textContent = "Done";
      head.textContent = cut ? cut[1] : endLine; what.textContent = cut ? cut[2] : "";
      facts.textContent = ""; act.textContent = "";
      [["#watch", "Watch this run"], ["#setup", "Set it up"]].forEach(function (l) {
        if (!document.querySelector(l[0])) return;
        var a = el("a", null, l[1]); a.href = l[0]; act.appendChild(a);
      });
      count(steps.length);
    }
    function next() { if (at + 1 < steps.length) show(at + 1); else finish(); }
    again.addEventListener("click", function () { show(0); });
    if ("IntersectionObserver" in window) {      // it starts when it is in view, so the first stage is not missed
      var seen = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { seen.disconnect(); show(0); } }, { threshold: 0.3 });
      seen.observe(run);
    } else show(0);
  });

  // ---------------------------------------------------------------- the lessons
  each(document.querySelectorAll("[data-lesson]"), function (box) {
    var svg = box.querySelector("svg"), list = box.querySelector("ol"), fig = box.querySelector("figure");
    if (!svg || !list || !fig) return;
    var lines = Array.prototype.slice.call(list.children), parts = svg.querySelectorAll("[data-b]"), last = lines.length - 1;
    box.classList.add("live");
    var say = el("p", "say"); say.setAttribute("aria-live", "polite");
    var ctl = el("div", "ctl"), play = button("play", "Play"), back = button(null, "Back"), fwd = button(null, "Next"), pips = el("span", "pips");
    lines.forEach(function () { pips.appendChild(el("i")); });
    [play, back, fwd, pips].forEach(function (n) { ctl.appendChild(n); });
    fig.parentNode.insertBefore(say, fig.nextSibling);
    say.parentNode.insertBefore(ctl, say.nextSibling);
    var text = el("details", "lines");
    text.appendChild(el("summary", null, "Read this lesson as text"));
    list.parentNode.insertBefore(text, list); text.appendChild(list);
    text.open = !document.body.classList.contains("home");

    // With data-voice="lesson-1", each step has its narration, media/lesson-1-01.m4a on: Play speaks each line and moves on
    // when it ends. Without sound (turned off, blocked or missing) it moves on a timer, as before.
    var voice = box.getAttribute("data-voice"), root = document.documentElement.dataset.root || "", audio = null, mute = false;
    try { mute = localStorage.getItem("qz-voice") === "off"; } catch (e) { /* no storage: sound on */ }
    var sound = null;
    if (voice) {
      sound = button("sound", "");
      sound.setAttribute("aria-pressed", "true");
      ctl.insertBefore(sound, pips);
      var label = function () { sound.textContent = mute ? "Sound off" : "Sound on"; sound.setAttribute("aria-pressed", mute ? "false" : "true"); };
      label();
      sound.addEventListener("click", function () {
        mute = !mute; label();
        try { localStorage.setItem("qz-voice", mute ? "off" : "on"); } catch (e) { /* kept for this page only */ }
        if (mute && audio) { audio.pause(); if (playing) { clearTimeout(timer); tick(); } }
      });
    }
    function hush() { if (audio) { audio.onended = audio.onerror = null; audio.pause(); audio = null; } }

    var at = last, timer = null, playing = false, begun = false;
    function show(n) {
      at = Math.max(0, Math.min(last, n));
      each(parts, function (p) {
        var from = +p.getAttribute("data-b"), to = +(p.getAttribute("data-to") || 99);
        p.classList.toggle("on", at + 1 >= from && at + 1 <= to);
      });
      lines.forEach(function (li, k) { li.classList.toggle("now", k === at); });
      each(pips.children, function (p, k) { p.classList.toggle("on", k <= at); });
      say.textContent = lines[at].textContent;
      back.disabled = at === 0; fwd.disabled = at === last;
      if (!playing) play.textContent = at === last && begun ? "Play again" : "Play";
    }
    function stop() { playing = false; clearTimeout(timer); hush(); play.textContent = at === last && begun ? "Play again" : "Play"; }
    function after() { if (!playing) return; if (at < last) { show(at + 1); speak(); } else stop(); }
    function tick() {
      timer = setTimeout(after, 2400 + lines[at].textContent.length * 58);
    }
    function speak() {                            // this step's line in the narrator's voice, or the timer without it
      hush(); clearTimeout(timer);
      if (!voice || mute) { tick(); return; }
      var n = String(at + 1); if (n.length < 2) n = "0" + n;
      var a = audio = new Audio(root + "media/" + voice + "-" + n + ".m4a"), fell = false;
      var fall = function () { if (fell || a !== audio) return; fell = true; hush(); tick(); };
      a.onended = function () { if (a !== audio) return; audio = null; timer = setTimeout(after, 450); };
      a.onerror = fall;
      var p = a.play();
      if (p && p.catch) p.catch(fall);           // the browser would not play it: read on by the timer
    }
    play.addEventListener("click", function () {
      if (playing) { stop(); return; }
      if (at === last) show(0);
      playing = true; begun = true; play.textContent = "Pause"; speak();
    });
    back.addEventListener("click", function () { stop(); show(at - 1); });
    fwd.addEventListener("click", function () { stop(); show(at + 1); });
    lines.forEach(function (li, k) { li.addEventListener("click", function () { stop(); show(k); }); });
    show(last);                                   // at rest it shows the whole picture; Play builds it from the first step
  });

  // ---------------------------------------------------------------- one player, and its list
  each(document.querySelectorAll("[data-gallery]"), function (g) {
    var video = g.querySelector("video"), cap = g.querySelector("figcaption span"), get = g.querySelector("figcaption a");
    var rows = Array.prototype.slice.call(g.querySelectorAll("[data-play]"));
    if (!video || !rows.length) return;
    function put(a, start) {
      rows.forEach(function (r) { r.removeAttribute("aria-current"); });
      a.setAttribute("aria-current", "true");
      video.pause(); video.textContent = "";
      var src = el("source"); src.src = a.href; src.type = "video/mp4"; video.appendChild(src);
      if (a.getAttribute("data-vtt")) {
        var t = el("track"); t.kind = "captions"; t.srclang = "en"; t.label = "English"; t.src = a.getAttribute("data-vtt"); t["default"] = true;
        video.appendChild(t);
      }
      if (a.getAttribute("data-poster")) video.poster = a.getAttribute("data-poster"); else video.removeAttribute("poster");
      var title = a.getAttribute("data-title") || "", len = a.getAttribute("data-length");
      video.setAttribute("aria-label", title);
      if (cap) cap.textContent = title + (len ? " · " + len : "");
      if (get) get.href = a.href;
      video.load();
      if (start) { var p = video.play(); if (p && p.catch) p.catch(function () { /* the browser wants a click on the player first */ }); }
    }
    rows.forEach(function (a) {
      a.addEventListener("click", function (e) {
        e.preventDefault(); put(a, true);
        if (video.getBoundingClientRect().top < 70) video.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
      });
    });
    video.addEventListener("ended", function () {  // the parts of a run play one after another
      var k = rows.indexOf(g.querySelector('[data-play][aria-current="true"]'));
      if (k >= 0 && k + 1 < rows.length) put(rows[k + 1], true);
    });
  });

  // ---------------------------------------------------------------- the pictures of a run
  each(document.querySelectorAll("[data-shots]"), function (box) {
    var figs = Array.prototype.slice.call(box.querySelectorAll(".shot"));
    if (figs.length < 2) return;
    var ctl = el("div", "shots-ctl"), back = button(null, "Back"), fwd = button(null, "Next"), pips = el("span", "pips"), where = el("span", "where");
    figs.forEach(function (f, k) {
      var p = button(); p.setAttribute("aria-label", "Picture " + (k + 1));
      p.addEventListener("click", function () { go(k); });
      pips.appendChild(p);
    });
    [back, fwd, where, pips].forEach(function (n) { ctl.appendChild(n); });
    box.parentNode.insertBefore(ctl, box.nextSibling);
    var at = 0;
    function mark() {
      each(pips.children, function (p, k) { if (k === at) p.setAttribute("aria-current", "true"); else p.removeAttribute("aria-current"); });
      where.textContent = (at + 1) + " of " + figs.length;
      back.disabled = at === 0; fwd.disabled = at === figs.length - 1;
    }
    function go(n) {
      at = Math.max(0, Math.min(figs.length - 1, n));
      var f = figs[at];
      box.scrollTo({ left: f.offsetLeft - (box.clientWidth - f.offsetWidth) / 2, behavior: still ? "auto" : "smooth" });
      mark();
    }
    back.addEventListener("click", function () { go(at - 1); });
    fwd.addEventListener("click", function () { go(at + 1); });
    var wait = 0;
    box.addEventListener("scroll", function () {
      if (wait) return;
      wait = requestAnimationFrame(function () {
        wait = 0;
        var mid = box.scrollLeft + box.clientWidth / 2, best = 0, gap = Infinity;
        figs.forEach(function (f, k) { var d = Math.abs(f.offsetLeft + f.offsetWidth / 2 - mid); if (d < gap) { gap = d; best = k; } });
        if (best !== at) { at = best; mark(); }
      });
    });
    mark();
    if (!window.HTMLDialogElement) return;        // a click shows the picture at its full size
    var big = el("dialog", "zoom"), pic = el("img"), note = el("p");
    big.appendChild(pic); big.appendChild(note); document.body.appendChild(big);
    big.addEventListener("click", function () { big.close(); });
    figs.forEach(function (f) {
      var img = f.querySelector("img"), capt = f.querySelector("figcaption");
      if (!img) return;
      img.addEventListener("click", function () { pic.src = img.src; pic.alt = img.alt; note.textContent = capt ? capt.textContent : ""; big.showModal(); });
    });
  });

  // ---------------------------------------------------------------- the home page's sections
  var tabs = document.querySelector(".tabs");
  if (tabs) {
    var links = Array.prototype.slice.call(tabs.querySelectorAll('a[href^="#"]')), heads = [];
    links.forEach(function (a) { var h = document.getElementById(decodeURIComponent(a.hash.slice(1))); if (h) heads.push([h, a]); });
    var busy = 0;
    var spy = function () {
      busy = 0;
      var line = window.innerHeight * 0.38, cur = null;
      heads.forEach(function (p) { if (p[0].getBoundingClientRect().top < line) cur = p[1]; });
      links.forEach(function (a) { if (a === cur) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
      if (cur && tabs.scrollWidth > tabs.clientWidth) tabs.scrollLeft = cur.offsetLeft - 24;
    };
    window.addEventListener("scroll", function () { if (!busy) busy = requestAnimationFrame(spy); }, { passive: true });
    spy();
  }
})();
