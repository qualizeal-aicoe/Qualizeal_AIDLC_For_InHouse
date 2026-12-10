/* Ask the assistant every question of a set and count: node site/assistant_eval.js <built site> [set.json]
   The set is assistant-golden.json unless another is named (assistant-heldout.json: questions never used for tuning).
   Prints one JSON line: how many questions about the Studio found a right page, how many questions about anything
   else were declined, how many greetings were greeted; then each miss. Exit code 1 when a threshold is missed:
   nine in ten answers right, every outside question declined, every greeting greeted. A set may lower the last two
   with "floor": {"answers": 0.8, "outside": 0.9, "talk": 0.75}. */
"use strict";
var fs = require("fs"), path = require("path"), vm = require("vm");
var out = path.resolve(process.argv[2]), here = __dirname;      // "_site" is a folder, not a module's name
var box = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(out, "assets", "assistant-kb.js"), "utf8"), box);
var core = require(path.join(out, "assets", "assistant-core.js"));
var gold = JSON.parse(fs.readFileSync(process.argv[3] || path.join(here, "assistant-golden.json"), "utf8"));
var floor = gold.floor || {};
var bot = function () { return core.create(box.window.QZ_KB); };
var miss = [], right = 0, declined = 0, greeted = 0;
gold.answers.forEach(function (g) {
  var a = bot().ask(g.q), page = a.page ? a.page.split("#")[0] : "(" + a.kind + ")";
  var hit = a.kind === "answer" && g.pages.some(function (w) { return w.indexOf("#") >= 0 ? w === a.page : w === page; });   // "page" or "page#part"
  if (hit) right++; else miss.push("answer: " + g.q + " -> " + (a.page || a.kind));
});
gold.outside.forEach(function (q) {
  var a = bot().ask(q);
  if (a.kind === "outside") declined++; else miss.push("outside: " + q + " -> " + (a.page || a.kind));
});
gold.talk.forEach(function (g) {
  var a = bot().ask(g.q);
  if (a.kind === g.kind) greeted++; else miss.push("talk: " + g.q + " -> " + (a.page || a.kind));
});
var size = bot();
console.log(JSON.stringify({ pieces: size.size, words: size.words, answers: right + "/" + gold.answers.length,
  outside: declined + "/" + gold.outside.length, talk: greeted + "/" + gold.talk.length }));
miss.forEach(function (m) { console.log("  miss " + m); });
var ok = right / gold.answers.length >= (floor.answers || 0.9) && declined / gold.outside.length >= (floor.outside || 1) &&
  greeted / gold.talk.length >= (floor.talk || 1);
process.exit(ok ? 0 : 1);
