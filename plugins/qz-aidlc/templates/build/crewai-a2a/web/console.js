/* Refund Desk console: one page over the agent's HTTP interface (agent/server.py). Every text from the server is put on
   the page as text, never as HTML. Who is asking goes in X-Demo-User, which the server accepts only on a laptop. */
(function () {
  "use strict";
  var API = String(window.DESK_API || "").replace(/\/+$/, "");
  var APPROVERS = { ana: true };
  var $ = function (id) { return document.getElementById(id); };
  var who = $("who"), form = $("ask"), message = $("message"), send = $("send"), results = $("results");
  var waiting = $("waiting"), waitNote = $("wait-note"), status = $("status"), offline = $("offline");

  try { var saved = localStorage.getItem("desk-who"); if (saved) who.value = saved; } catch (e) { /* no storage: start as sam */ }

  function call(method, path, body) {
    return fetch(API + path, {
      method: method,
      headers: Object.assign({ "X-Demo-User": who.value }, body ? { "Content-Type": "application/json" } : {}),
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      return r.text().then(function (t) {
        var data = {};
        try { data = t ? JSON.parse(t) : {}; } catch (e) { data = { error: "the desk sent something that is not JSON" }; }
        return { status: r.status, data: data };
      });
    });
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function chain(agents) {
    var names = (agents || []).map(function (a) { return a.agent; });
    return names.filter(function (n, i) { return i === 0 || n !== names[i - 1]; }).join(" → ");
  }

  function card(question, r, extra) {
    var li = el("li", "result");
    li.setAttribute("data-testid", "result");
    li.setAttribute("data-outcome", r.outcome || "error");
    if (question) li.appendChild(el("p", "q", question));
    var reply = el("p", "reply", r.output || r.error || "");
    reply.setAttribute("data-testid", "reply");
    li.appendChild(reply);
    var meta = el("div", "meta");
    var badge = el("span", "badge " + (r.outcome || "error"), (r.outcome || "error").replace(/_/g, " "));
    badge.setAttribute("data-testid", "outcome");
    meta.appendChild(badge);
    if (r.agents && r.agents.length) {
      var a = el("span", "agents", chain(r.agents));
      a.setAttribute("data-testid", "agents");
      meta.appendChild(a);
    }
    if (r.thread_id) meta.appendChild(el("span", "", "run " + r.thread_id.slice(0, 12)));
    if (extra) meta.appendChild(el("span", "", extra));
    li.appendChild(meta);
    results.insertBefore(li, results.firstChild);
    return li;
  }

  function describe(w) {
    var p = (w.waiting_for || [])[0] || {};
    var args = p.args || {};
    var what = p.name === "issue_refund" ? "Refund " + Number(args.amount || 0).toFixed(2) + " on " + (args.order_id || "?") : (p.name || "an action");
    return what + " · asked by " + (w.asked_by || "?");
  }

  function loadWaiting() {
    waiting.textContent = "";
    if (!APPROVERS[who.value]) {
      waitNote.textContent = "Only an approver sees what waits. Ask as ana to answer it.";
      return Promise.resolve();
    }
    waitNote.textContent = "Loading…";
    return call("GET", "/runs").then(function (res) {
      if (res.status !== 200) { waitNote.textContent = res.data.error || "Could not load what waits."; return; }
      var list = res.data.waiting || [];
      waitNote.textContent = list.length ? list.length + " waiting. Nobody answers a request they made." : "Nothing waits for a person.";
      list.forEach(function (w) {
        var li = el("li", "item");
        li.setAttribute("data-testid", "waiting-item");
        li.setAttribute("data-thread", w.thread);
        li.appendChild(el("p", "", describe(w)));
        if (w.message) li.appendChild(el("p", "muted", "“" + w.message + "”"));
        var actions = el("div", "actions");
        ["approve", "decline"].forEach(function (verb) {
          var b = el("button", verb === "decline" ? "decline" : "", verb === "approve" ? "Approve" : "Decline");
          b.type = "button";
          b.setAttribute("data-testid", verb);
          b.addEventListener("click", function () { answer(w, verb, li); });
          actions.appendChild(b);
        });
        li.appendChild(actions);
        waiting.appendChild(li);
      });
    }, offlineNote);
  }

  function answer(w, verb, li) {
    li.querySelectorAll("button").forEach(function (b) { b.disabled = true; });
    return call("POST", "/runs/" + w.thread + "/" + verb).then(function (res) {
      if (res.status === 200) {
        card(describe(w), res.data, (verb === "approve" ? "approved by " : "declined by ") + (res.data.answered_by || who.value));
        return loadWaiting();
      }
      var err = el("p", "error", res.data.error || ("The desk answered " + res.status + "."));
      err.setAttribute("data-testid", "error");
      li.appendChild(err);
      li.querySelectorAll("button").forEach(function (b) { b.disabled = false; });
    }, offlineNote);
  }

  function offlineNote() {
    offline.hidden = false;
    offline.textContent = "";
    offline.appendChild(el("strong", "", "The desk is not answering"));
    offline.appendChild(document.createTextNode(API ? " at " + API + ". Start it on this computer, allowing this page: " :
      ". Start it from the project folder: "));
    var cmd = API ? "AGENT_CORS_ORIGINS=" + location.origin + " uv run python -m agent.server" : "uv run python -m agent.server";
    offline.appendChild(el("code", "", cmd));
    offline.appendChild(document.createTextNode(" Then reload this page."));
    status.textContent = "Not connected";
  }

  function health() {
    return fetch(API + "/health").then(function (r) { return r.json(); }).then(function (h) {
      offline.hidden = true;
      status.textContent = "Connected to " + (API || location.origin) + " · " + h.waiting + " waiting";
    }, offlineNote);
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = message.value.trim();
    if (!text) return;
    send.disabled = true;
    call("POST", "/ask", { message: text }).then(function (res) {
      card(text, res.status === 200 || res.status === 202 ? res.data : { outcome: "error", error: res.data.error || ("The desk answered " + res.status + ".") });
      message.value = "";
      return Promise.all([loadWaiting(), health()]);
    }, offlineNote).then(function () { send.disabled = false; message.focus(); });
  });
  who.addEventListener("change", function () {
    try { localStorage.setItem("desk-who", who.value); } catch (e) { /* the choice lasts for this page only */ }
    loadWaiting();
  });
  $("refresh").addEventListener("click", function () { loadWaiting(); health(); });
  health().then(loadWaiting);
})();
