/* The guide's assistant: it finds the piece of the guide that answers a question, and says so when there is none.
   No AI model and no server. Four ways of matching are combined, so a question need not use the guide's words:
     1. words, weighted by where they are found (a heading counts for more than a paragraph), as BM25F does;
     2. other ways of asking: each piece can carry the questions people put for it, and a question close to one counts;
     3. meaning by company: words that keep turning up in the same pieces count as near each other
        (random indexing, Sahlgren 2005), so "price" can lean towards a piece that only says "cost";
     4. spelling: a word the guide does not have is read as the nearest word that it does have, by edit distance.
   The words decide the order and the meaning only adjusts it. Whether to answer at all is decided on the words alone:
   a question the guide's own words do not cover is declined, never guessed at. */
(function (root) {
  "use strict";

  var STOP = {};
  ("a an the is are was were be been being do does did doing can could should would will shall may might must i you we they he she it " +
   "my your our their his her me us them to of in on at for with and or but if so as by from that this these those what which who whom " +
   "whose how when where why there here have has had having not no yes please tell show give about into than then just also any some " +
   "more most very want need know get got use using used make made am im ive id its let lets say says said mean means meant thing things " +
   "something anything everything anyone someone anywhere somewhere really actually exactly kindly would like one ok okay hey hi hello " +
   "help now next week today here im new between many much own create creates created creating happen happens happened happening " +
   "whether while lot lots bit whats hows wheres whos thats explain describe define until dont doesnt didnt cant wont isnt arent wasnt").split(" ").forEach(function (w) { STOP[w] = 1; });

  function stem(w) {
    if (w.length > 6 && /[st]ions?$/.test(w)) w = w.replace(/ions?$/, "");          // adoption -> adopt, decisions -> decis
    if (w.length > 4 && /ies$/.test(w)) return w.slice(0, -3) + "y";
    if (w.length > 4 && /(ch|sh|ss|x|z)es$/.test(w)) return w.slice(0, -2);
    if (w.length > 5 && /ing$/.test(w)) { w = w.slice(0, -3); return /([^aeiouls])\1$/.test(w) ? w.slice(0, -1) : w; }
    if (w.length > 4 && /ed$/.test(w) && !/eed$/.test(w)) { w = w.slice(0, -2); return /([^aeiouls])\1$/.test(w) ? w.slice(0, -1) : w; }
    if (w.length > 3 && /s$/.test(w) && !/(ss|us|is)$/.test(w)) w = w.slice(0, -1);
    return w.length > 3 && /e$/.test(w) ? w.slice(0, -1) : w;      // save, saved and saving all become "sav"; code and coding, "cod"
  }

  function create(kb) {
    var pieces = kb.pieces, N = pieces.length;

    // words that mean the same are read as one word; a phrase is joined first ("pull request" -> its group's first word)
    var same = {}, phrases = [];
    (kb.same || []).forEach(function (group) {
      var head = stem(group[0].replace(/[^a-z0-9]+/g, ""));
      group.forEach(function (term) {
        var t = term.toLowerCase();
        if (/[^a-z0-9]/.test(t)) phrases.push([new RegExp("\\b" + t.replace(/[^a-z0-9]+/g, "[^a-z0-9]+") + "(?:s|es)?\\b", "g"), " " + head + " "]);
        else same[stem(t)] = head;
      });
    });
    phrases.sort(function (a, b) { return b[0].source.length - a[0].source.length; });

    function terms(text, keepStop) {
      var s = " " + String(text).toLowerCase().replace(/[’']/g, "") + " ";
      phrases.forEach(function (p) { s = s.replace(p[0], p[1]); });
      var out = [];
      s.split(/[^a-z0-9]+/).forEach(function (w) {
        if (!w || (!keepStop && STOP[w]) || (w.length < 2 && !/\d/.test(w))) return;
        w = stem(w);
        out.push(same[w] || w);
      });
      return out;
    }

    // the index: each piece's words by field
    var FIELD = { h: 3.2, q: 3.0, p: 1.1, x: 1.0 }, B = 0.72, K1 = 1.4;
    var asks = {};
    (kb.ask || []).forEach(function (a) { var k = a.to + (a.h ? "|" + a.h : ""); (asks[k] = asks[k] || []).push(a.q.join(" . ")); });
    var seenAsk = {};
    var docs = pieces.map(function (p) {
      var q = "", byHead = p.u + "|" + p.h;
      if (asks[byHead]) q = asks[byHead].join(" . ");               // other ways people ask for this piece
      else if (asks[p.u] && p.m && !seenAsk[p.u]) { q = asks[p.u].join(" . "); seenAsk[p.u] = 1; }   // or for the part at this link
      var ways = q ? q.split(" . ").map(function (w) { var o = {}; terms(w).forEach(function (t) { o[t] = 1; }); return o; }) : [];
      var f = { h: terms(p.h), q: terms(q), p: p.mt ? [] : terms(p.p), x: p.mt ? [] : terms(p.x) }, tf = {}, all = {};   // a mentor is found by its title and ways of asking
      Object.keys(f).forEach(function (k) {
        tf[k] = {};
        f[k].forEach(function (t) { tf[k][t] = (tf[k][t] || 0) + 1; all[t] = 1; });
      });
      return { tf: tf, len: { h: f.h.length, q: f.q.length, p: f.p.length, x: f.x.length }, all: all, ways: ways };
    });
    var avg = { h: 0, q: 0, p: 0, x: 0 }, df = {};
    docs.forEach(function (d) {
      Object.keys(avg).forEach(function (k) { avg[k] += d.len[k] / N; });
      Object.keys(d.all).forEach(function (t) { df[t] = (df[t] || 0) + 1; });
    });
    var vocab = Object.keys(df), maxIdf = Math.log(1 + (N - 0.5) / 1.5);
    function idf(t) { return df[t] ? Math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5)) : maxIdf; }

    // spelling: letter triples of every word the guide has
    var tri = {};
    function triples(w) { var s = "^" + w + "$", out = []; for (var i = 0; i + 3 <= s.length; i++) out.push(s.slice(i, i + 3)); return out; }
    vocab.forEach(function (w) { if (w.length > 3) triples(w).forEach(function (g) { (tri[g] = tri[g] || []).push(w); }); });
    function edits(a, b, most) {                       // how many single-letter changes turn a into b (up to most)
      if (Math.abs(a.length - b.length) > most) return most + 1;
      var prev = [], cur = [], i, j;
      for (j = 0; j <= b.length; j++) prev[j] = j;
      for (i = 1; i <= a.length; i++) {
        cur = [i];
        for (j = 1; j <= b.length; j++) {
          cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
          if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) cur[j] = Math.min(cur[j], prev[j - 2] !== undefined ? prev2[j - 2] + 1 : cur[j]);
        }
        var prev2 = prev; prev = cur;
      }
      return prev[b.length];
    }
    var unsure = {};
    function nearest(w) {
      if (w.length < 4 || /\d/.test(w)) return null;
      var most = w.length > 7 ? 2 : 1, cand = {}, best = null, bestD = most + 1;
      triples(w).forEach(function (g) { (tri[g] || []).forEach(function (v) { cand[v] = 1; }); });
      Object.keys(cand).forEach(function (v) {
        if (w.length === 4 && v.length === 4) return;                // a short word with one letter changed is another word: wifi is not wiki
        var d = edits(w, v, most);
        if (d < bestD || (d === bestD && best && df[v] > df[best])) { best = v; bestD = d; }
      });
      if (bestD > most) return null;
      if (bestD > 1 || w.length < 6) unsure[best] = 1;              // read as that word, but not relied on to say what the question is about
      return best;
    }

    // meaning by company: a fixed random signature for each piece; a word is the sum of the signatures of the pieces it is in
    var D = 192, seed = 20261210;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    var sig = docs.map(function () { var s = []; for (var i = 0; i < 6; i++) s.push([Math.floor(rnd() * D), rnd() < 0.5 ? -1 : 1]); return s; });
    var wordVec = {};
    docs.forEach(function (d, i) {
      Object.keys(d.all).forEach(function (t) {
        if (df[t] > N * 0.25) return;
        var v = wordVec[t] || (wordVec[t] = new Float32Array(D));
        sig[i].forEach(function (s) { v[s[0]] += s[1]; });
      });
    });
    function vecOf(list) {
      var v = new Float32Array(D), any = false;
      list.forEach(function (t) { var w = wordVec[t]; if (!w) return; any = true; var g = idf(t); for (var k = 0; k < D; k++) v[k] += g * w[k]; });
      if (!any) return null;
      var n = 0; for (var k = 0; k < D; k++) n += v[k] * v[k];
      n = Math.sqrt(n) || 1; for (k = 0; k < D; k++) v[k] /= n;
      return v;
    }
    var docVec = docs.map(function (d) { return vecOf(Object.keys(d.all)); });

    var ours = {}, strong = {};
    (kb.ours || []).forEach(function (w) { terms(w, true).forEach(function (t) { ours[t] = 1; }); });
    (kb.strong || []).forEach(function (w) { terms(w, true).forEach(function (t) { strong[t] = 1; ours[t] = 1; }); });
    // the guide's own words are also learned from it: a word that several headings, or ways of asking, use
    var inHeads = {};
    docs.forEach(function (d, i) {
      if (pieces[i].mt) return;                       // a mentor's words do not widen what counts as the guide's own
      var once = {};
      ["h", "q"].forEach(function (k) { Object.keys(d.tf[k]).forEach(function (t) { if (!once[t]) { once[t] = 1; inHeads[t] = (inHeads[t] || 0) + 1; } }); });
    });
    var general = {};                                 // words the guide uses but does not explain: other people's products
    (kb.general || []).forEach(function (w) { terms(w, true).forEach(function (t) { general[t] = 1; }); });
    function anchor(t) { return !unsure[t] && !/^\d+$/.test(t) && !!(ours[t] || inHeads[t] >= 2); }
    function weight(t) { return idf(t) * (unsure[t] ? 0.55 : strong[t] ? 1.6 : anchor(t) ? 1 : /^\d+$/.test(t) ? 0.3 : 0.55); }

    function rank(q, defining) {
      var words = [], seen = {};
      q.forEach(function (t) { if (!seen[t]) { seen[t] = 1; words.push(t); } });
      var totalIdf = 0; words.forEach(function (t) { totalIdf += weight(t); });
      var scored = docs.map(function (d, i) {
        var s = 0, hit = 0, head = 0;
        words.forEach(function (t) {
          var w = 0;
          Object.keys(FIELD).forEach(function (k) {
            var n = d.tf[k][t];
            if (n) w += FIELD[k] * n / (1 - B + B * d.len[k] / (avg[k] || 1));
          });
          if (w) { s += weight(t) * w / (K1 + w); hit += weight(t); if (d.tf.h[t] || d.tf.q[t]) head += weight(t); }
        });
        var like = 0;                                  // how close the question is to a way people ask for this piece
        d.ways.forEach(function (way) {
          var both = 0, either = 0;
          words.forEach(function (t) { either += idf(t); if (way[t]) both += idf(t); });
          Object.keys(way).forEach(function (t) { if (!seen[t]) either += idf(t); });
          if (either && both / either > like) like = both / either;
        });
        if (like >= 0.5) s += 8 * like + (like >= 0.9 ? 5 : 0);    // the question is one of the ways people ask for this piece
        var hs = 0, hn = 0;                            // how much of the heading the question is, and the other way round
        Object.keys(d.tf.h).forEach(function (t) { hn += weight(t); if (seen[t]) hs += weight(t); });
        var title = hn ? Math.min(hs / hn, hs / (totalIdf || 1)) : 0;
        if (title >= 0.5) s += 7 * title;
        if (s && totalIdf) s *= Math.pow(hit / totalIdf, 1.5);      // a piece with every word of the question comes before one with half of them
        if (defining && d.len.h && d.len.h <= words.length && words.every(function (t) { return d.tf.h[t]; }) && /glossary/.test(pieces[i].u)) s += 9;
        return { i: i, s: s, hit: hit, head: head, like: like, title: title };
      }).filter(function (r) { return r.s > 0; }).sort(function (a, b) { return b.s - a.s; });
      var qv = vecOf(words), near = [];
      if (qv) {
        near = docVec.map(function (v, i) { var c = 0; if (v) for (var k = 0; k < D; k++) c += v[k] * qv[k]; return { i: i, c: c }; })
          .sort(function (a, b) { return b.c - a.c; }).slice(0, 40);
      }
      var close = {};
      near.forEach(function (r) { close[r.i] = Math.max(0, r.c); });
      var fused = scored.slice(0, 60).map(function (r) { return { i: r.i, f: r.s * (1 + 0.2 * (close[r.i] || 0)), r: r }; });
      fused.sort(function (a, b) { return b.f - a.f; });
      var total = 0; words.forEach(function (t) { total += weight(t); });
      return { list: fused, total: total, words: words };
    }

    function shown(p) {
      if (p.mt) return p.b.map(function (b) { return b[0] === "code" ? ["code", b[1], ""] : b; });   // a mentor's answer is shown whole
      var out = [], text = 0, items = 0, codeShown = false, tab = "";
      for (var i = 0; i < p.b.length && out.length < 8; i++) {
        var kind = p.b[i][0], t = p.b[i][1];
        if (kind === "tab") { if (codeShown) break; tab = t; continue; }
        if (kind === "code") { if (codeShown) continue; codeShown = true; out.push(["code", t, tab]); continue; }
        if (kind === "li") { if (items++ < 6) out.push(["li", t]); continue; }
        if (text > 420) continue;
        text += t.length; out.push(["p", t.length > 460 ? t.slice(0, t.lastIndexOf(" ", 440)) + " …" : t]);
      }
      return out;
    }

    // What the decision to answer is made on. All of it is weighed by how rare each word is in the guide:
    //   known   the share of the question the guide has words for at all
    //   own     the share that is the guide's own vocabulary
    //   cover   the share the best piece contains; head: in its heading; like: closeness to a way people ask for it
    function features(r, top) {
      var total = r.total || 1, known = 0, own = 0, anchors = 0;
      r.words.forEach(function (t) { if (df[t] && !unsure[t]) known += weight(t); if (df[t] && anchor(t)) { own += weight(t); anchors++; } });
      return { n: r.words.length, known: known / total, own: own / total, anchors: anchors, strong: r.words.some(function (t) { return strong[t]; }), listed: r.words.some(function (t) { return ours[t]; }),
        allGeneral: r.words.length > 0 && r.words.every(function (t) { return general[t]; }),
        cover: top ? top.r.hit / total : 0, head: top ? top.r.head / total : 0, like: top ? top.r.like : 0, title: top ? top.r.title : 0,
        mentor: !!(top && pieces[top.i].mt) };
    }
    var CHORE = /^(?:please |can you |could you )?(?:(?:write|compose|draft|generate|give|make) (?:me )?(?:a |an |some |the )?(?:python|java\w*|sql|c\+\+|code|program|script|function|regex|poem|essay|song|haiku|letter|email|joke)\b|translate\b|calculate\b|solve\b|compute\b|convert\b|sing\b|draw\b|summari[sz]e\b)/;
    function decide(low, f, defining) {
      if (!f.n || !f.cover) return false;
      if (defining && f.allGeneral) return false;                  // "what is Docker": the guide uses it, and explains only its own
      if (f.like >= 0.6 && (f.n >= 2 || f.like >= 0.9)) return true;   // it is a way people ask for this piece (one word: all of it)
      if (f.mentor && f.n <= 3 && f.like < 0.5 && f.title < 0.5) return false;
      if (f.n >= 3 && f.like < 0.5 && f.head < 0.15 && !(f.strong && f.cover >= 0.6)) return false;   // nothing it asks names a part of the guide: hand it to Claude   // a short question goes to a mentor only when it is close to its title or ways of asking
      if (/^who(s| is| was| are| were)\b/.test(low)) return false;   // who somebody is: the guide names no one
      if (/^who\b/.test(low) && f.cover < 0.9) return false;         // who did something: only when the guide has every word of it
      if (/\d\s*(times|plus|minus|x|\*|\+|\/|divided by|multiplied by)\s*\d/.test(low)) return false;   // sums
      if (CHORE.test(low)) return false;                           // a job for a general assistant, not a question about the Studio
      if (f.n >= 2 && f.title >= 0.6 && f.cover >= 0.8) return true;   // it is close to a heading of the guide, as a pasted error message is
      if (f.known < (f.n <= 2 ? 0.6 : 0.5) || !f.anchors) return false;   // mostly words the guide does not have, or none of its own
      if (f.n === 1 && !f.strong) return f.title >= 0.8 || f.listed;   // one ordinary word: only if a piece is headed with it
      if (defining) return f.head >= 0.99 || f.title >= 0.5 || (f.strong && f.cover >= 0.6);   // "what is X": X has to head a piece of the guide
      if (f.strong) return f.cover >= 0.33;                         // it names something that is the Studio's alone
      return f.cover >= 0.6 || (f.own >= 0.75 && f.cover >= 0.45) || (f.own >= 0.5 && f.cover >= 0.5 && f.head >= 0.35);
    }

    var talk = kb.talk || {}, last = null, lastMentor = null;
    function say(kind) { return { kind: kind, text: talk[kind], chips: kb.chips || [] }; }
    function answer(p, related, chips) {
      return { kind: "answer", title: p.h, where: p.h === p.p ? p.s : p.p, blocks: shown(p), page: p.u, related: related, chips: chips || [],
        link: { u: p.u, label: p.mt ? "Read more in the guide" : "Open this part of the guide" } };
    }
    // after a mentor's answer, "tell me more" opens the part of the guide it came from
    var MORE = /^(?:tell me more|more|more please|go on|continue|details|more details|go deeper|elaborate|an? example|example|show me an example|give me an example|how exactly|in detail)$/;
    function deeper() {
      var u = lastMentor.u, home = null;
      pieces.forEach(function (p) { if (!home && !p.mt && p.u === u) home = p; });
      if (!home) pieces.forEach(function (p) { if (!home && !p.mt && p.m && p.u.split("#")[0] === u.split("#")[0]) home = p; });
      return home;
    }

    function ask(text) {
      var raw = String(text || "").trim(), low = raw.toLowerCase().replace(/[!?.,]+$/g, "").trim();
      if (!low) return say("unclear");
      var greeting = /^(hi+|hello+|hey+|hola|namaste|namaskar|yo|greetings|good\s*(morning|afternoon|evening|day))\b[\s,!.]*/;
      var hadHello = greeting.test(low);
      low = low.replace(greeting, "").replace(/^(there|team|assistant|bot|qz)\b[\s,!.]*/, "").trim();
      if (!low) return say("hello");
      if (/^(how are you|how r u|how do you do|whats up|what's up|sup)\b/.test(low)) return say("hello");
      if (/^((ok|okay|thanks|thank you|alright)[\s,]+)?(bye|goodbye|see you|see ya|cya|good night|take care)\b/.test(low)) return say("bye");
      if (/^(thanks|thank you|thank u|thx|ty|great|nice|cool|awesome|perfect|good|got it|ok|okay|cheers)\b/.test(low) && low.split(/\s+/).length <= 5) return say("thanks");
      if (/^(who|what) are you$|^what (can|do) you (do|help|know|answer)\b|^help( me)?$|^how can you help\b|^what can i ask\b|^what are you for$/.test(low)) return say("about");
      if (/\bare you (an? )?(ai|llm|gpt|chatgpt|claude|bot|robot|human|person|real)\b|\bdo you use (an? )?(ai|llm|model)\b/.test(low)) return say("kind");

      if (lastMentor && MORE.test(low)) {
        var home = deeper();
        if (home) { var from = lastMentor; lastMentor = null; return answer(home, from.see || [], from.next); }
      }

      low = low.replace(/^(?:(?:please|so|ok|okay|well|and)[\s,]+)*(?:(?:can|could|would|will) you (?:please )?|i (?:want|would like|need) to (?:know|understand|learn) |do you know |i wonder )?(?:(?:explain|tell me|describe|show me|say)(?: to me)?(?: about)?\s+)?(?=\S)/, function (m) { return /explain|tell me|describe/.test(m) ? "explain " : ""; });
      low = low.replace(/^(explain )?what (a |an |the )?([\w-]+(?: [\w-]+)?) (is|are|means?)$/, "what is $2$3").replace(/^explain what is /, "what is ");
      unsure = {};
      var q = terms(low).map(function (t) { return df[t] ? t : (nearest(t) || t); });
      if (last && q.length <= 1 && /^(and|how|why|more|what about|show|on|for|in)\b/.test(low)) q = q.concat(last);
      if (!q.length) return say(hadHello ? "hello" : "unclear");
      // "what is X", "explain X", "what does X mean", and nothing after it: a question that asks for a definition
      var defining = /^(?:what(?:s| is| are)|define|explain|describe|meaning of|what do you mean by) (?:a |an |the )?[\w.-]+(?: [\w.-]+)?$|^what does (?:a |an |the )?[\w.-]+(?: [\w.-]+)? (?:mean|stand for)$/.test(low);
      var r = rank(q, defining && q.length <= 3), top = r.list[0];
      var f = features(r, top);
      var enough = decide(low, f, defining);
      if (!enough) {                                   // declined; when the question is about the Studio, hand it to Claude
        lastMentor = null;
        var out = say("outside");
        if (f.anchors && f.known >= 0.5 && talk.unsure) { out.text = talk.unsure; out.claude = raw; }
        return out;
      }
      last = r.words.slice(0, 6);
      var p = pieces[top.i], related = [], seenU = {};
      lastMentor = p.mt ? p : null;
      if (p.mt) return answer(p, p.see || [], p.next);
      seenU[p.u] = 1;
      r.list.slice(1, 8).forEach(function (x) {
        var o = pieces[x.i];
        if (o.mt) return;
        if (related.length < 3 && !seenU[o.u] && x.r.hit / (r.total || 1) >= 0.5) { seenU[o.u] = 1; related.push({ u: o.u, label: o.h === o.p ? o.p : o.p + ": " + o.h }); }
      });
      return answer(p, related);
    }

    function explain(text) {                           // for the people who tune it: the words read, what was weighed, the first pieces
      var low = String(text).toLowerCase().replace(/[!?.,]+$/g, "").trim();
      var q = terms(low).map(function (t) { return df[t] ? t : (nearest(t) || t); }), r = rank(q), f = features(r, r.list[0]);
      Object.keys(f).forEach(function (k) { if (typeof f[k] === "number") f[k] = +f[k].toFixed(2); });
      return { words: r.words, unknown: r.words.filter(function (t) { return !df[t]; }), own: r.words.filter(anchor), weighed: f,
        top: r.list.slice(0, 3).map(function (x) { return pieces[x.i].u + " | " + pieces[x.i].h.slice(0, 40); }) };
    }

    return { ask: ask, explain: explain, size: N, words: vocab.length };
  }

  var api = { create: create };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.QZAssistant = api;
})(typeof window !== "undefined" ? window : this);
