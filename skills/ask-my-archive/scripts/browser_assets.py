"""Markup, styling and client-side search for the archive browser.

Two literal strings in this file are ANCHORS that build_index.py depends on and that are
marked ANCHOR where they appear: the app div in SHELL, immediately before which emit_html()
inserts the JSON index block and which audit_browser() then looks for after that block, and
`function fold(` in JS, the first application function after it. Renaming or reformatting
either one fails the build; change build_index.py in the same commit.

Imported by build_index.py. Nothing here touches the filesystem or the network.
The emitted page has no external references of any kind: no fonts, no scripts,
no images, no analytics. It does not use localStorage or sessionStorage, which
fail silently in several document viewers.
"""

CSS = """
*,*::before,*::after{box-sizing:border-box}
:root{
  color-scheme:light;
  --plane:#f4f3ef; --surface:#fcfcfb; --raise:#ffffff;
  /* --ink-3 carries the source path under every result, the one line this whole page
     exists to deliver. At #898781 it measured 3.24:1 on --plane and failed WCAG AA.
     #6a6862 keeps the warm grey tone and measures 5.02:1 on --plane, 5.43:1 on --surface. */
  --ink:#0b0b0b; --ink-2:#52514e; --ink-3:#6a6862;
  --rule:rgba(11,11,11,.10); --rule-soft:rgba(11,11,11,.06);
  --accent:#2a78d6; --accent-ink:#1c5cab; --accent-soft:rgba(42,120,214,.10);
  --mark:#fbe6a2; --mark-ink:#3a2f00;
  --warn:#8a6100; --warn-bg:#fdf5e3; --warn-line:#eda100;
  --serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,"Times New Roman",serif;
  --sans:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
@media (prefers-color-scheme:dark){
 :root:where(:not([data-theme="light"])){
  color-scheme:dark;
  --plane:#0d0d0d; --surface:#1a1a19; --raise:#222220;
  --ink:#ffffff; --ink-2:#c3c2b7; --ink-3:#9c9a92;
  --rule:rgba(255,255,255,.12); --rule-soft:rgba(255,255,255,.07);
  --accent:#3987e5; --accent-ink:#86b6ef; --accent-soft:rgba(57,135,229,.14);
  --mark:#4a3c07; --mark-ink:#ffe9a8;
  --warn:#f0c975; --warn-bg:#2a2213; --warn-line:#a87f14;
 }
}
:root[data-theme="dark"]{
  color-scheme:dark;
  --plane:#0d0d0d; --surface:#1a1a19; --raise:#222220;
  --ink:#ffffff; --ink-2:#c3c2b7; --ink-3:#9c9a92;
  --rule:rgba(255,255,255,.12); --rule-soft:rgba(255,255,255,.07);
  --accent:#3987e5; --accent-ink:#86b6ef; --accent-soft:rgba(57,135,229,.14);
  --mark:#4a3c07; --mark-ink:#ffe9a8;
  --warn:#f0c975; --warn-bg:#2a2213; --warn-line:#a87f14;
}
html{-webkit-text-size-adjust:100%}
body{
  margin:0;background:var(--plane);color:var(--ink);font-family:var(--sans);
  font-size:15px;line-height:1.55;-webkit-font-smoothing:antialiased;
}
.wrap{max-width:1220px;margin:0 auto;padding:0 22px 96px}

/* ---- masthead ---- */
header.top{border-bottom:1px solid var(--rule);padding:34px 0 20px;margin-bottom:26px}
.top .eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--ink-3);margin:0 0 10px}
.top h1{font-family:var(--serif);font-weight:600;font-size:clamp(26px,3.6vw,40px);line-height:1.12;margin:0;letter-spacing:-.01em}
.top .sub{color:var(--ink-2);margin:10px 0 0;font-size:13.5px}
.top .bar{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:baseline;justify-content:space-between}
.coverline{font-size:13.5px;color:var(--ink-2);margin:14px 0 0}
.coverline b{color:var(--ink);font-variant-numeric:tabular-nums}
button.link{background:none;border:0;padding:0;font:inherit;color:var(--accent-ink);cursor:pointer;text-decoration:underline;text-underline-offset:3px}
button.link:hover{color:var(--accent)}
.ghost{
  font:inherit;font-size:12.5px;background:var(--surface);color:var(--ink-2);
  border:1px solid var(--rule);border-radius:999px;padding:5px 13px;cursor:pointer;
}
.ghost:hover{color:var(--ink);border-color:var(--ink-3)}

/* ---- coverage panel ---- */
.panel{
  border:1px solid var(--rule);background:var(--surface);border-radius:10px;
  padding:18px 20px;margin:18px 0 0;display:none
}
.panel.open{display:block;overflow-x:auto}
.panel h2{font-family:var(--serif);font-size:17px;margin:0 0 6px;font-weight:600}
.panel p{margin:0 0 14px;color:var(--ink-2);font-size:13px;max-width:70ch}
table.cov{width:100%;border-collapse:collapse;font-size:12.5px}
table.cov th{
  text-align:left;font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;
  color:var(--ink-3);font-weight:600;padding:0 12px 7px 0;border-bottom:1px solid var(--rule)
}
table.cov td{padding:8px 12px 8px 0;border-bottom:1px solid var(--rule-soft);vertical-align:top}
table.cov td.f{font-family:var(--mono);font-size:11.5px;word-break:break-all;color:var(--ink)}
/* not nowrap: "file larger than the size limit" is 31 characters and forced the whole
   page to scroll sideways on a 320px phone. */
table.cov td.r{color:var(--warn);white-space:normal;min-width:9ch}
table.cov td.d{color:var(--ink-2)}

/* ---- layout ---- */
.cols{display:grid;grid-template-columns:290px minmax(0,1fr);gap:34px;align-items:start}
@media (max-width:900px){.cols{grid-template-columns:1fr;gap:22px}}
aside{position:sticky;top:18px}
@media (max-width:900px){aside{position:static}}
fieldset{border:0;border-top:1px solid var(--rule);margin:0 0 18px;padding:16px 0 0}
fieldset:first-of-type{border-top:0;padding-top:0}
legend{
  font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-3);
  padding:0;margin:0 0 10px;font-weight:600
}
label.f{display:block;font-size:12px;color:var(--ink-2);margin:0 0 5px}
input[type=text],input[type=search],select{
  width:100%;font:inherit;font-size:14px;color:var(--ink);background:var(--surface);
  border:1px solid var(--rule);border-radius:8px;padding:9px 11px
}
input:focus-visible,button:focus-visible,select:focus-visible{
  outline:2px solid var(--accent);outline-offset:2px
}
.searchbox input{font-size:16px;padding:13px 14px;border-color:var(--ink-3)}
.hint{font-size:11.5px;color:var(--ink-3);margin:7px 0 0;line-height:1.5}
.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.check{display:flex;gap:9px;align-items:flex-start;font-size:12.5px;color:var(--ink-2);margin:0 0 7px;cursor:pointer}
.check input{margin:3px 0 0;flex:0 0 auto;accent-color:var(--accent)}
.doclist{max-height:230px;overflow:auto;border:1px solid var(--rule);border-radius:8px;padding:9px 11px;background:var(--surface)}
.doclist .check{font-size:12px;margin-bottom:6px}
.doclist .nm{word-break:break-word}
.count{color:var(--ink-3);font-variant-numeric:tabular-nums}
.notice{
  font-size:12px;color:var(--warn);background:var(--warn-bg);
  border-left:2px solid var(--warn-line);padding:8px 11px;border-radius:0 6px 6px 0;margin:10px 0 0
}

/* ---- results ---- */
.resulthead{
  display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;justify-content:space-between;
  border-bottom:1px solid var(--rule);padding-bottom:10px;margin-bottom:6px
}
.resulthead .n{font-size:12.5px;color:var(--ink-2);font-variant-numeric:tabular-nums}
.resulthead .n b{color:var(--ink)}
article.hit{border-bottom:1px solid var(--rule-soft);padding:20px 0 18px}
article.hit:last-child{border-bottom:0}
.hit .file{font-family:var(--serif);font-size:17px;font-weight:600;letter-spacing:-.005em;margin:0;color:var(--ink)}
/* The citation line. It is the deliverable, so it gets body-secondary ink, not the
   faintest colour on the page. */
.hit .path{font-family:var(--mono);font-size:11.5px;color:var(--ink-2);margin:3px 0 0;word-break:break-all}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 0}
.chip{
  font-size:11px;letter-spacing:.02em;border:1px solid var(--rule);border-radius:999px;
  padding:3px 9px;color:var(--ink-2);background:var(--surface);white-space:nowrap
}
.chip.loc{border-color:var(--accent);color:var(--accent-ink);background:var(--accent-soft)}
.chip.soft{background:var(--warn-bg);border-color:var(--warn-line);color:var(--warn)}
blockquote.passage{
  margin:12px 0 0;padding:0 0 0 16px;border-left:2px solid var(--rule);
  font-family:var(--serif);font-size:15.5px;line-height:1.62;color:var(--ink);
  white-space:pre-wrap;word-break:break-word
}
blockquote.passage mark{background:var(--mark);color:var(--mark-ink);padding:0 1px;border-radius:2px}
.acts{display:flex;gap:14px;margin:11px 0 0;flex-wrap:wrap}
.acts button{font-size:12px}
.copied{font-size:12px;color:var(--accent-ink)}
.empty{border:1px solid var(--rule);border-radius:10px;padding:28px 26px;background:var(--surface);margin-top:18px}
.empty h2{font-family:var(--serif);font-size:20px;margin:0 0 8px;font-weight:600}
.empty p{margin:0 0 10px;color:var(--ink-2);font-size:13.5px;max-width:64ch}
.empty p:last-child{margin-bottom:0}
footer.foot{
  margin-top:44px;padding-top:18px;border-top:1px solid var(--rule);
  font-size:11.5px;color:var(--ink-3);line-height:1.65;max-width:88ch
}
footer.foot b{color:var(--ink-2)}
.loader{border:1px solid var(--warn-line);background:var(--warn-bg);border-radius:10px;padding:24px 26px;margin:34px 0 22px;max-width:760px}
.loader .eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--ink-3);margin:0 0 8px}
.loader h2{font-family:var(--serif);font-size:clamp(22px,3vw,30px);margin:0;font-weight:600;color:var(--ink)}
.loader input[type=file]{font:inherit;font-size:13px;color:var(--ink-2)}
.loader h2{font-family:var(--serif);font-size:18px;margin:0 0 6px;font-weight:600;color:var(--ink)}
.loader p{margin:0 0 12px;font-size:13px;color:var(--ink-2);max-width:72ch}

/* ---- print: an archivist has to be able to put a search result in a file ---- */
.printonly{display:none}
@media print{
  .printonly{display:block;font-family:var(--serif);font-size:12pt;margin:0 0 6mm}
  @page{margin:16mm 14mm}
  :root,:root[data-theme="dark"]{
    color-scheme:light;
    --plane:#fff; --surface:#fff; --raise:#fff;
    --ink:#000; --ink-2:#2b2b2b; --ink-3:#4a4a4a;
    --rule:#999; --rule-soft:#ccc; --accent-ink:#000; --accent-soft:transparent;
    --mark:transparent; --mark-ink:#000; --warn:#000; --warn-bg:#fff; --warn-line:#000;
  }
  body{background:#fff;font-size:10.5pt}
  .wrap{max-width:none;padding:0}
  aside,.acts,.ghost,#more,.loader,.searchbox{display:none!important}
  .cols{display:block}
  .panel{display:block!important;overflow:visible;border:0;padding:0;margin-top:10mm}
  .panel p{max-width:none}
  .doclist{max-height:none}
  table.cov{page-break-inside:auto}
  table.cov td.r{color:#000}
  article.hit{break-inside:avoid;page-break-inside:avoid;border-bottom:1px solid #ccc}
  blockquote.passage{border-left:2px solid #000}
  blockquote.passage mark{background:transparent;font-weight:700;text-decoration:underline}
  .chip{border-color:#666}
  .notice{border-left:2px solid #000;background:#fff}
  footer.foot{break-before:page;page-break-before:always;max-width:none;font-size:9pt;color:#000}
  header.top{border-bottom:2px solid #000}
}
"""


JS = r"""
(function(){
"use strict";

var RAW = document.getElementById("archive-index");
var IX = null;

/* This table must stay aligned character for character with FOLD_FROM / FOLD_TO in
   build_index.py. --verify runs this file under node and compares the two folds string
   by string, because a one-character drift between them means the command line and this
   page give opposite answers from the same index. */
var FROM = "\u00e0\u00e1\u00e2\u00e3\u00e4\u00e5\u00e7\u00e8\u00e9\u00ea\u00eb\u00ec\u00ed\u00ee\u00ef\u00f1\u00f2\u00f3\u00f4\u00f5\u00f6\u00f9\u00fa\u00fb\u00fc\u00fd\u00ff"
         + "\u00c0\u00c1\u00c2\u00c3\u00c4\u00c5\u00c7\u00c8\u00c9\u00ca\u00cb\u00cc\u00cd\u00ce\u00cf\u00d1\u00d2\u00d3\u00d4\u00d5\u00d6\u00d9\u00da\u00db\u00dc\u00dd\u0178"
         + "\u2019\u2018\u201c\u201d\u2013\u2014\u00a0";
var TO   = "aaaaaaceeeeiiiinooooouuuuyy"
         + "aaaaaaceeeeiiiinooooouuuuyy"
         + "''\"\"-- ";
var MAP = Object.create(null);
for (var i=0;i<FROM.length;i++){ MAP[FROM.charAt(i)] = TO.charAt(i); }

/* Strictly length-preserving fold: one character in, one character out, so the match
   offsets computed here stay valid against the original passage. String.toLowerCase is
   NOT length-preserving ("\u0130" lower-cases to two characters), which silently drifted
   every highlight after it and mis-centred the snippet window. */
var NON_ASCII = /[^\x00-\x7f]/;
var FOLDABLE  = /[^\x00-\x7f]|[A-Z]/g;
function foldChar(c){
  var m = MAP[c];
  if (m !== undefined) return m;
  var l = c.toLowerCase();
  return l.length === 1 ? l : c;   /* U+0130 and friends are left alone, not expanded */
}
/* ANCHOR. build_index.py's audit_browser() looks for the literal string "function fold("
   in the emitted page, in the text AFTER the index block, to prove the application script
   did not end up inside that block. Renaming this function breaks the browser check. */
function fold(s){
  /* Fast path: ASCII toLowerCase maps A-Z to a-z one for one, so it is length-preserving.
     Slow path touches only non-ASCII characters and capitals. Both are exact. */
  if (!NON_ASCII.test(s)) return s.toLowerCase();
  return s.replace(FOLDABLE, foldChar);
}
function esc(s){
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}
function el(id){ return document.getElementById(id); }

var FOLDED = [];      /* folded chunk text, parallel to IX.chunks */
var DOCBY = {};       /* doc id -> doc record */
var STATE = { q:"", docs:null, from:null, to:null, fromRaw:"", toRaw:"", undated:true,
              limit:120, sort:"rel" };
/* Printing and "Expand all" must show the SAME passage the copy button copies. The print
   stylesheet used to render the elided snippet, so a printed capital-account exhibit began
   "… United States dollars)" with the line naming the partner and the year cut off. */
var PRINT_FULL = false, EXPAND_ALL = false, PRE_PRINT_LIMIT = 120;

/* ---------- date helpers ---------- */
function parseBound(s, isEnd){
  s = (s||"").trim();
  if (!s) return null;
  var m = s.match(/^(\d{4})(?:[-\/](\d{1,2}))?(?:[-\/](\d{1,2}))?$/);
  if (!m) return null;
  var y = m[1];
  var mo = m[2] ? ("0"+m[2]).slice(-2) : (isEnd ? "12" : "01");
  var d  = m[3] ? ("0"+m[3]).slice(-2) : (isEnd ? "31" : "01");
  return y + "-" + mo + "-" + d;
}
/* Every date the document carries. A range matches if ANY of them falls inside it.
   Filtering on one chosen date dropped 9 of 12 documents from a range that should have
   matched most of them: a letter dated 24 July 2025 that mentions the 2024 period end in
   its first lines was filed under 2024 and vanished from a 2025 search. */
function statedDates(doc){
  var out = (doc.dl && doc.dl.length) ? doc.dl.slice() : (doc.cd ? [doc.cd] : []);
  if (doc.sb && out.indexOf(doc.sb) < 0) out.push(doc.sb);
  return out;
}
/* The only date certain enough to place a document in a sequence, or null. Ordering by
   the earlier reading of an ambiguous "06/07/2025" put a reply five days before the
   letter it answered, and nothing on screen said so. */
function sortDate(doc){
  if (doc.sb) return doc.sb;
  if (doc.ds === "stated" && doc.cd) return doc.cd;
  return null;
}
function dateLabel(doc){
  if (doc.sb)
    return doc.sb + " · set by hand, not read from the document"
         + (doc.dl && doc.dl.length ? " (it states " + doc.dl.join(", ") + ")" : "");
  if (doc.cd) {
    if (doc.ds === "conflicting")
      return "no single document date · states " + doc.dl.join(", ")
           + " · not placed in date order";
    if (doc.ds === "ambiguous")
      return doc.dl.join(" or ") + " · AMBIGUOUS numeric date, day/month order unknown "
           + "· not placed in date order";
    return doc.cd + " · stated in opening text";
  }
  return (doc.fm || "no date") + " · file timestamp, not a stated date";
}
function dateIsSoft(doc){
  return !doc.sb && (!doc.cd || doc.ds === "conflicting" || doc.ds === "ambiguous");
}

/* ---------- query ---------- */
function parseQuery(q){
  var terms = [], neg = [], m;
  var re = /"([^"]+)"|(-?)(\S+)/g;
  while ((m = re.exec(q)) !== null){
    if (m[1] !== undefined){ terms.push(fold(m[1])); }
    else if (m[2] === "-"){ if (m[3].length) neg.push(fold(m[3])); }
    else { terms.push(fold(m[3])); }
  }
  return { terms: terms.filter(function(t){return t.length>0;}), neg: neg };
}
function allRanges(hay, terms){
  var r = [], t, at, i;
  for (i=0;i<terms.length;i++){
    t = terms[i]; at = 0;
    while (true){
      at = hay.indexOf(t, at);
      if (at < 0) break;
      r.push([at, at+t.length]);
      at += t.length;
      if (r.length > 400) return r;
    }
  }
  r.sort(function(a,b){ return a[0]-b[0]; });
  return r;
}

/* ---------- search ---------- */
function inRange(doc){
  var ds = statedDates(doc), i;
  if (!ds.length) return STATE.undated;          /* no date stated anywhere in the text */
  if (!STATE.from && !STATE.to) return true;
  for (i=0;i<ds.length;i++){
    if ((!STATE.from || ds[i] >= STATE.from) && (!STATE.to || ds[i] <= STATE.to)) return true;
  }
  return false;
}
function docPasses(doc){
  if (STATE.docs && !STATE.docs[doc.id]) return false;
  if (STATE.from || STATE.to) return inRange(doc);
  return true;
}
function run(){
  var q = parseQuery(STATE.q);
  var hits = [], excludedUndated = 0, excludedDocs = 0, excludedDates = 0, seenDocs = {};
  var i, j, ch, doc, hay, ok, score, rr;

  for (i=0;i<IX.chunks.length;i++){
    ch = IX.chunks[i];
    doc = DOCBY[ch.d];
    if (!doc) continue;
    /* Every exclusion is counted, once, under one heading. An uncounted exclusion lets
       the page say "not found in this archive" when the user has simply unticked the
       documents; a double-counted one made the excluded total larger than the archive. */
    if (STATE.docs && !STATE.docs[doc.id]){
      if (!seenDocs["f"+doc.id]){ seenDocs["f"+doc.id]=1; excludedDocs++; }
    } else if ((STATE.from || STATE.to) && !inRange(doc)){
      if (statedDates(doc).length === 0){
        if (!seenDocs["u"+doc.id]){ seenDocs["u"+doc.id]=1; excludedUndated++; }
      } else if (!seenDocs["d"+doc.id]){ seenDocs["d"+doc.id]=1; excludedDates++; }
    }
    if (!docPasses(doc)) continue;
    hay = FOLDED[i];
    if (q.terms.length === 0 && q.neg.length === 0){ continue; }
    ok = true; score = 0;
    for (j=0;j<q.terms.length;j++){
      var c = 0, at = 0;
      while (true){ at = hay.indexOf(q.terms[j], at); if (at<0) break; c++; at += q.terms[j].length; }
      if (c === 0){ ok = false; break; }
      score += c + (q.terms[j].indexOf(" ") >= 0 ? 6 : 0);
    }
    if (!ok) continue;
    for (j=0;j<q.neg.length;j++){ if (hay.indexOf(q.neg[j]) >= 0){ ok = false; break; } }
    if (!ok) continue;
    rr = allRanges(hay, q.terms);
    hits.push({ ci:i, doc:doc, score:score, ranges:rr });
  }
  sortHits(hits);
  render(hits, q, {undated:excludedUndated, docs:excludedDocs, dates:excludedDates});
}

/* Sorting by date places only the documents that carry a date certain enough to place.
   The rest follow in their own group, with a line on screen saying why, because a
   chronology assembled from dates the documents do not assert is not a chronology. */
function sortHits(hits){
  if (STATE.sort === "rel"){
    hits.sort(function(a,b){
      if (b.score !== a.score) return b.score - a.score;
      var ad = sortDate(a.doc) || "9999", bd = sortDate(b.doc) || "9999";
      if (ad !== bd) return ad < bd ? -1 : 1;
      return a.ci - b.ci;
    });
    return;
  }
  var late = STATE.sort === "late";
  hits.sort(function(a,b){
    var ak = sortDate(a.doc), bk = sortDate(b.doc);
    if ((ak === null) !== (bk === null)) return ak === null ? 1 : -1;
    if (ak !== null && ak !== bk) return late ? (ak < bk ? 1 : -1) : (ak < bk ? -1 : 1);
    if (b.score !== a.score) return b.score - a.score;
    return a.ci - b.ci;
  });
}

function snippet(text, ranges, full){
  var start = 0, end = text.length, trimHead = false, trimTail = false;
  if (!full && text.length > 460 && ranges.length){
    start = Math.max(0, ranges[0][0] - 150);
    end = Math.min(text.length, Math.max(ranges[0][1] + 300, start + 440));
    while (start > 0 && !/\s/.test(text.charAt(start-1))) start--;
    while (end < text.length && !/\s/.test(text.charAt(end))) end++;
    trimHead = start > 0; trimTail = end < text.length;
  }
  var out = "", cur = start, k, a, b;
  for (k=0;k<ranges.length;k++){
    a = ranges[k][0]; b = ranges[k][1];
    if (b <= cur || a >= end) continue;
    if (a < cur) a = cur;
    if (a > cur) out += esc(text.slice(cur, a));
    out += "<mark>" + esc(text.slice(a, Math.min(b,end))) + "</mark>";
    cur = Math.min(b, end);
  }
  out += esc(text.slice(cur, end));
  return (trimHead ? "… " : "") + out + (trimTail ? " …" : "");
}

function citation(hit, text){
  var doc = hit.doc, ch = IX.chunks[hit.ci];
  return '"' + text.trim() + '"\n— ' + doc.p + ", " + ch.l + "\n"
       + "Document date: " + dateLabel(doc) + "\n"
       + "Archive: " + IX.meta.name + ", indexed " + IX.meta.built;
}

/* The breakdown of what a filter excluded, as one clause with balanced brackets.
   The opening bracket used to be emitted inside the document-filter branch and the
   closing one inside the date branch, so filtering by date alone - the ordinary case -
   printed "were not searched 9 by the date range)." A dangling number and an unmatched
   bracket read as a rendering glitch and get dismissed, on the one sentence whose job is
   to stop a user reading an empty filter as an empty archive. Built as a list instead. */
function exclusionClause(excl){
  var bits = [];
  if (excl.docs)    bits.push(excl.docs + " by the document filter");
  if (excl.dates)   bits.push(excl.dates + " because no date they state falls in the date range");
  if (excl.undated) bits.push(excl.undated + " because they state no date at all");
  if (!bits.length) return "";
  return " (" + bits.join(", ") + ")";
}

function badBoundNotice(){
  var msgs = [];
  if (STATE.fromRaw && !STATE.from) msgs.push('"' + esc(STATE.fromRaw) + '" (From)');
  if (STATE.toRaw && !STATE.to) msgs.push('"' + esc(STATE.toRaw) + '" (To)');
  if (!msgs.length) return "";
  return '<div class="notice">The date ' + msgs.join(" and ") + ' was not understood, so the '
       + 'date filter is <b>not applied</b> and every date is being searched. Write a year '
       + '(1990), a year and month (1990-06), or a full date (1990-06-24).</div>';
}

function render(hits, q, excl){
  var box = el("results"), head = el("rhead"), i;
  var warn = badBoundNotice();
  el("printq").textContent = STATE.q.trim()
    ? 'Search: "' + STATE.q.trim() + '" — ' + IX.meta.name + ', indexed ' + IX.meta.built
    : IX.meta.name + ', indexed ' + IX.meta.built;
  el("more").hidden = !(hits && hits.length > STATE.limit);
  if (!STATE.q.trim()){
    head.innerHTML = '<span class="n">Type a word or phrase to search <b>'
      + IX.meta.chunks + '</b> passages from <b>' + IX.meta.readable + '</b> documents.</span>';
    box.innerHTML = '<div class="empty"><h2>Nothing searched yet</h2>'
      + '<p>Search matches the words as written in the documents, letter for letter: type the '
      + 'shortest stem, so "renew" rather than "renewal", or you will miss the sentence you want. '
      + 'Put a phrase in quotation marks to match it exactly. Put a minus sign in front of a word '
      + 'to exclude passages containing it.</p>'
      + '<p>Every result shows the file it came from, where in that file, and the passage itself, unedited.</p></div>'
      + warn;
    return;
  }
  var shown = Math.min(hits.length, STATE.limit);
  var docSet = {}, nDocs = 0;
  for (i=0;i<hits.length;i++){ if(!docSet[hits[i].doc.id]){docSet[hits[i].doc.id]=1;nDocs++;} }

  head.innerHTML = '<span class="n"><b>' + hits.length + '</b> passage'
    + (hits.length===1?"":"s") + ' in <b>' + nDocs + '</b> document' + (nDocs===1?"":"s")
    + (hits.length > shown ? ', showing the first ' + shown : '') + '.</span>'
    + '<span class="n">Searched ' + IX.meta.readable + ' of ' + IX.meta.considered + ' files.</span>';

  if (hits.length === 0){
    /* A filtered-out result is NOT a statement about the archive. Say which it is. */
    var filtered = excl.docs + excl.dates + excl.undated;
    if (filtered > 0){
      box.innerHTML = '<div class="empty"><h2>No results inside the current filter</h2>'
        + '<p><b>' + filtered + '</b> of <b>' + IX.docs.length + '</b> documents are excluded by the '
        + 'filters you have set and were <b>not searched</b>'
        + exclusionClause(excl)
        + '. <b>This is not an answer about the archive.</b> Click "Select all" and clear the date '
        + 'range to search everything, then read the result again.</p></div>' + warn;
      return;
    }
    box.innerHTML = '<div class="empty"><h2>Not found in this archive</h2>'
      + '<p>No passage in the indexed documents contains that. This is an answer, not a failure: '
      + 'as far as this index goes, the archive does not say it.</p>'
      + '<p>Before concluding it is not there, check three things. Search matches literal words, '
      + 'so try the shortest stem: "renew" finds renews, renewal and renewed, where "renewal" finds '
      + 'none of them. A filter may be hiding it, so clear the document and date filters. '
      + 'And the material may sit in one of the <b>' + IX.meta.unreadable
      + '</b> files that could not be read, listed under coverage at the top of this page.</p></div>'
      + warn;
    return;
  }
  box.innerHTML = warn;
  if (excl.undated > 0){
    box.innerHTML += '<div class="notice">' + excl.undated + ' document(s) carrying no stated date are '
      + 'excluded by the current date filter. Tick "include documents with no stated date" to see them.</div>';
  }
  if (excl.docs > 0){
    box.innerHTML += '<div class="notice">' + excl.docs + ' of ' + IX.docs.length + ' document(s) are '
      + 'excluded by the document filter and were not searched. Click "Select all" to search '
      + 'everything.</div>';
  }
  if (excl.dates > 0){
    box.innerHTML += '<div class="notice">' + excl.dates + ' document(s) state no date inside the '
      + 'date range and were not searched. A document is kept if <b>any</b> date written in its '
      + 'opening text falls in the range.</div>';
  }
  if (STATE.sort !== "rel"){
    var unplaced = 0, seen = {};
    for (i=0;i<hits.length;i++){
      if (sortDate(hits[i].doc) === null && !seen[hits[i].doc.id]){
        seen[hits[i].doc.id] = 1; unplaced++;
      }
    }
    if (unplaced > 0){
      box.innerHTML += '<div class="notice">' + unplaced + ' of the documents in these results do '
        + 'not state one certain date, so they are <b>not placed in the sequence</b>: they follow '
        + 'the dated ones, in best-match order. Their dates are on each result. To place one, open '
        + 'the file, read the date off the page, and have whoever built this index record it with '
        + '<code>--set-date</code> and rebuild.</div>';
    }
  }

  var frag = document.createDocumentFragment();
  for (i=0;i<shown;i++){
    var h = hits[i], ch = IX.chunks[h.ci], doc = h.doc;
    var art = document.createElement("article");
    art.className = "hit";
    art.innerHTML =
      '<p class="file">' + esc(doc.n) + '</p>'
      + '<p class="path">' + esc(doc.p) + '</p>'
      + '<div class="chips"><span class="chip loc">' + esc(ch.l) + '</span>'
      + '<span class="chip' + (dateIsSoft(doc) ? ' soft' : '') + '">' + esc(dateLabel(doc)) + '</span>'
      + '<span class="chip">' + esc(doc.e.replace(".","").toUpperCase()) + '</span>'
      /* Tracked changes are live in this file: the deleted wording and its replacement are
         both in the passage below, run together. Say so where it is read and copied. */
      + (doc.rl ? '<span class="chip soft">tracked changes live: old and new wording both '
                + 'shown, run together</span>' : '')
      + '</div>'
      + '<blockquote class="passage">' + snippet(ch.t, h.ranges, PRINT_FULL || EXPAND_ALL)
      + '</blockquote>'
      + '<div class="acts"><button class="link js-full">Show the full passage</button>'
      + '<button class="link js-copy">Copy passage with its source</button>'
      + '<span class="copied" hidden>Copied</span></div>';
    (function(art, h, ch){
      var bq = art.querySelector("blockquote");
      var full = PRINT_FULL || EXPAND_ALL;
      art.querySelector(".js-full").textContent = full ? "Show less" : "Show the full passage";
      art.querySelector(".js-full").addEventListener("click", function(){
        full = !full;
        bq.innerHTML = snippet(ch.t, h.ranges, full);
        this.textContent = full ? "Show less" : "Show the full passage";
      });
      art.querySelector(".js-copy").addEventListener("click", function(){
        var note = art.querySelector(".copied");
        var txt = citation(h, ch.t);
        var done = function(){ note.hidden = false; setTimeout(function(){ note.hidden = true; }, 1800); };
        if (navigator.clipboard && navigator.clipboard.writeText){
          navigator.clipboard.writeText(txt).then(done, function(){ fallback(txt, done); });
        } else { fallback(txt, done); }
      });
    })(art, h, ch);
    frag.appendChild(art);
  }
  box.appendChild(frag);
}
function fallback(txt, done){
  var ta = document.createElement("textarea");
  ta.value = txt; ta.setAttribute("readonly",""); ta.style.position="fixed"; ta.style.opacity="0";
  document.body.appendChild(ta); ta.select();
  try { document.execCommand("copy"); done(); } catch(e){ window.prompt("Copy the citation:", txt); }
  document.body.removeChild(ta);
}

/* ---------- document filter list ---------- */
function buildDocList(filterText){
  var box = el("doclist"), i, doc, n = 0, html = "";
  var ft = fold(filterText || "");
  for (i=0;i<IX.docs.length;i++){
    doc = IX.docs[i];
    if (ft && fold(doc.p).indexOf(ft) < 0) continue;
    n++;
    if (n > 400) continue;
    var on = !STATE.docs || STATE.docs[doc.id];
    html += '<label class="check"><input type="checkbox" data-doc="' + doc.id + '"'
          + (on ? " checked" : "") + '><span class="nm">' + esc(doc.n)
          + ' <span class="count">(' + doc.c + ')</span></span></label>';
  }
  if (n === 0) html = '<p class="hint">No file name matches that.</p>';
  if (n > 400) html += '<p class="hint">Showing 400 of ' + n + ' matching files. Narrow the filter.</p>';
  box.innerHTML = html;
  var boxes = box.querySelectorAll("input[type=checkbox]");
  for (i=0;i<boxes.length;i++){
    boxes[i].addEventListener("change", function(){
      if (!STATE.docs){
        STATE.docs = {};
        for (var k=0;k<IX.docs.length;k++) STATE.docs[IX.docs[k].id] = true;
      }
      STATE.docs[this.getAttribute("data-doc")] = this.checked;
      run();
    });
  }
}

/* ---------- coverage ---------- */
function buildCoverage(){
  var m = IX.meta, i, rows = "";
  var pages = IX.unread_pages || [];
  /* Files read in FULL whose tracked changes are still live. They used to arrive in
     unread_pages, where every sentence on this page called them unsearchable; they are the
     opposite case and they carry their own list now. */
  var red = IX.redlined || [];
  el("coverline").innerHTML =
    'This index covers <b>' + m.readable + '</b> of <b>' + m.considered + '</b> document files in the folder ('
    + m.chunks + ' passages). <b>' + m.unreadable + '</b> could not be read.'
    /* A file count is not coverage. A PDF with one scanned page among typed ones opens
       cleanly, counts as read, and hides a page no search here can reach. */
    + (pages.length ? ' <b>' + pages.length + '</b> page(s) inside the files that were read '
        + 'yielded no text and are <b>not</b> in the index.'
        : ' Every page of every file that was read yielded text.')
    + (red.length ? ' <b>' + red.length + '</b> file(s) were read in full but still carry live '
        + 'tracked changes, so the old wording and the new are both indexed, run together.' : '')
    + (m.skipped ? ' ' + m.skipped + ' system, hidden or linked item(s) were not treated as '
        + 'documents' + (m.links ? ', including ' + m.links + ' linked folder(s) that were not '
        + 'followed and whose contents are not searched here' : '') + '.' : '')
    + ' <button class="link" id="covtoggle">'
    + (m.unreadable || pages.length
        ? 'See what is not in the index (' + m.unreadable + ' file(s), ' + pages.length + ' page(s))'
        : 'See coverage detail') + '</button>';
  for (i=0;i<IX.unreadable.length;i++){
    rows += '<tr><td class="f">' + esc(IX.unreadable[i].p) + '</td><td class="r">'
          + esc(IX.unreadable[i].r) + '</td><td class="d">' + esc(IX.unreadable[i].d || "") + '</td></tr>';
  }
  /* A page inside a file that opened is not an unreadable file, and it is not covered
     either. It gets its own row, naming the page. */
  for (i=0;i<pages.length;i++){
    rows += '<tr><td class="f">' + esc(pages[i].p) + '</td><td class="r">'
          + esc(pages[i].loc) + ': ' + esc(pages[i].r) + '</td><td class="d">'
          + esc(pages[i].d || "") + '</td></tr>';
  }
  /* A redlined .docx is the reverse case: nothing is missing from the index, and that is
     the problem. Its row says what is doubled, not what is absent. */
  for (i=0;i<red.length;i++){
    rows += '<tr><td class="f">' + esc(red[i].p) + '</td><td class="r">'
          + esc(red[i].r) + '</td><td class="d">' + esc(red[i].d || "") + '</td></tr>';
  }
  /* A linked folder is not an unreadable file and is not a .DS_Store either. It is a
     whole branch of the archive that was never opened, so it gets its own rows. */
  var sk = IX.skipped || [];
  for (i=0;i<sk.length;i++){
    if (String(sk[i].r).indexOf("symbolic link") !== 0) continue;
    rows += '<tr><td class="f">' + esc(sk[i].p) + '</td><td class="r">'
          + esc(sk[i].r) + '</td><td class="d">' + esc(sk[i].d || "") + '</td></tr>';
  }
  el("covbody").innerHTML = rows ||
    '<tr><td class="d" colspan="3">Every document file in the folder was read, and every page '
    + 'inside them yielded text.</td></tr>';
  el("covtoggle").addEventListener("click", function(){
    var p = el("covpanel");
    p.classList.toggle("open");
    this.textContent = p.classList.contains("open") ? "Hide coverage detail"
      : (m.unreadable || pages.length
          ? 'See what is not in the index (' + m.unreadable + ' file(s), ' + pages.length + ' page(s))'
          : 'See coverage detail');
  });
}

/* ---------- boot ---------- */
function start(data){
  IX = data;
  var i;
  for (i=0;i<IX.docs.length;i++) DOCBY[IX.docs[i].id] = IX.docs[i];
  FOLDED = new Array(IX.chunks.length);
  for (i=0;i<IX.chunks.length;i++) FOLDED[i] = fold(IX.chunks[i].t);

  el("app").hidden = false;
  var ld = el("loadpanel"); if (ld) ld.style.display = "none";
  document.title = IX.meta.name + " — archive browser";
  el("archname").textContent = IX.meta.name;
  /* The folder NAME only. This file is the one that gets emailed; the full path stays
     in the index file the owner keeps. */
  el("archsub").textContent = "Indexed " + IX.meta.built + " from the folder "
    + (IX.meta.root_display || "indexed by its owner");
  buildCoverage();
  buildDocList("");

  var q = el("q");
  var t = null;
  q.addEventListener("input", function(){
    STATE.q = q.value;
    if (t) clearTimeout(t);
    t = setTimeout(run, 110);
  });
  el("docfilter").addEventListener("input", function(){ buildDocList(this.value); });
  el("alldocs").addEventListener("click", function(){ STATE.docs = null; buildDocList(el("docfilter").value); run(); });
  el("nodocs").addEventListener("click", function(){
    STATE.docs = {};
    for (var k=0;k<IX.docs.length;k++) STATE.docs[IX.docs[k].id] = false;
    buildDocList(el("docfilter").value); run();
  });
  el("from").addEventListener("input", function(){
    STATE.fromRaw = this.value.trim(); STATE.from = parseBound(this.value,false); run(); });
  el("to").addEventListener("input", function(){
    STATE.toRaw = this.value.trim(); STATE.to = parseBound(this.value,true); run(); });
  el("undated").addEventListener("change", function(){ STATE.undated = this.checked; run(); });
  el("more").addEventListener("click", function(){ STATE.limit += 200; run(); });
  el("sort").addEventListener("change", function(){ STATE.sort = this.value; run(); });
  el("expand").addEventListener("click", function(){
    EXPAND_ALL = !EXPAND_ALL;
    this.textContent = EXPAND_ALL ? "Trim passages" : "Expand all passages";
    run();
  });
  /* Printing must not silently truncate at the 120 results currently on screen, and must
     not print a trimmed passage. What is printed is what "Copy passage with its source"
     copies: the whole passage. */
  function enterPrint(){
    if (PRINT_FULL) return;
    PRINT_FULL = true; PRE_PRINT_LIMIT = STATE.limit; STATE.limit = 100000; run();
  }
  function leavePrint(){
    if (!PRINT_FULL) return;
    PRINT_FULL = false; STATE.limit = PRE_PRINT_LIMIT; run();
  }
  el("print").addEventListener("click", function(){
    enterPrint();
    window.print();
    setTimeout(leavePrint, 1500);   /* for browsers that never fire afterprint */
  });
  if (window.addEventListener){
    window.addEventListener("beforeprint", enterPrint);
    window.addEventListener("afterprint", leavePrint);
  }
  var attr = document.documentElement.getAttribute("data-theme");
  var dark = attr ? (attr === "dark")
    : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  el("theme").textContent = dark ? "Light" : "Dark";
  el("theme").addEventListener("click", function(){
    var cur = document.documentElement.getAttribute("data-theme");
    var next = cur === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    this.textContent = next === "dark" ? "Light" : "Dark";
  });
  document.addEventListener("keydown", function(e){
    if (e.key === "/" && document.activeElement !== q){ e.preventDefault(); q.focus(); }
    if (e.key === "Escape" && document.activeElement === q){ q.value=""; STATE.q=""; run(); }
  });
  run();
  q.focus();
}

function boot(){
  if (RAW && RAW.textContent.trim().length > 2){
    try { start(JSON.parse(RAW.textContent)); }
    catch (err){
      document.body.innerHTML = '<div class="wrap"><p style="padding:40px">The index embedded in this '
        + 'file could not be read: ' + esc(err.message) + '</p></div>';
    }
    return;
  }
  var picker = el("picker");
  if (!picker) return;
  picker.addEventListener("change", function(){
    var f = this.files && this.files[0];
    if (!f) return;
    var r = new FileReader();
    r.onload = function(){
      try { start(JSON.parse(r.result)); }
      catch (err){ el("loaderr").textContent = "That file is not a readable index: " + err.message; }
    };
    r.onerror = function(){ el("loaderr").textContent = "The file could not be read."; };
    r.readAsText(f);
  });
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
else boot();
})();
"""


SHELL = """<!DOCTYPE html>
<html lang="en" data-theme="__THEME__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
__CSS__
</style>
</head>
<body>
<div class="wrap">

<div class="loader" id="loadpanel" __LOADHIDE__>
  <p class="eyebrow">Archive browser</p>
  <h2>__NAME__</h2>
  <p style="margin-top:8px">This page needs its index file. The archive was too large to
     embed here, so the text sits beside it in
     <b>__SIDECAR__</b>. Both files travel together. Choose that file to open the archive.
     Nothing is uploaded: the file is read inside this page on your own machine.</p>
  <input type="file" id="picker" accept=".json,application/json">
  <p class="hint" id="loaderr" style="color:var(--warn)"></p>
</div>

<!-- ANCHOR. build_index.py's emit_html() inserts the JSON index block immediately before
     the div below, matching its opening tag as a literal string, and audit_browser() looks
     for that same tag after the block. Do not rename the id or reformat the tag without
     changing emit_html() and audit_browser() in build_index.py. -->
<div id="app" hidden>
<header class="top">
  <div class="bar">
    <div>
      <p class="eyebrow">Archive browser</p>
      <h1 id="archname"></h1>
      <p class="sub" id="archsub"></p>
    </div>
    <div class="acts"><button class="ghost" id="expand">Expand all passages</button>
    <button class="ghost" id="print">Print these results</button>
    <button class="ghost" id="theme">Dark</button></div>
  </div>
  <p class="coverline" id="coverline"></p>
  <div class="panel" id="covpanel">
    <h2>Coverage</h2>
    <p>Everything below is in the folder and is <b>not</b> in the index: whole files that could
       not be read, and single pages inside files that were read but that yielded no text — a
       scan or a photograph inside an otherwise typed document. Nothing here has been searched,
       so no result on this page can come from it. Read this list before concluding that the
       archive does not contain something. Any row that reads <i>tracked changes are live in
       this file</i> is the reverse case: that file was read in full, and both the old wording
       and the new are in the index, run together in the same passage.</p>
    <table class="cov">
      <thead><tr><th>File</th><th>What is missing, and why</th><th>Detail</th></tr></thead>
      <tbody id="covbody"></tbody>
    </table>
  </div>
</header>

<div class="cols">
  <aside>
    <fieldset class="searchbox">
      <legend>Search</legend>
      <label class="f" for="q">Words, or a "phrase in quotes"</label>
      <input type="search" id="q" autocomplete="off" spellcheck="false" placeholder="a word from the documents">
      <p class="hint">All words must appear in the same passage. Quotation marks match an exact
         phrase. A minus sign excludes a word. Press / to jump here.</p>
      <label class="f" for="sort" style="margin-top:12px">Order results by</label>
      <select id="sort">
        <option value="rel">Best match</option>
        <option value="early">Date, earliest first</option>
        <option value="late">Date, latest first</option>
      </select>
    </fieldset>

    <fieldset>
      <legend>Dates</legend>
      <div class="two">
        <div><label class="f" for="from">From</label><input type="text" id="from" placeholder="YYYY" inputmode="numeric"></div>
        <div><label class="f" for="to">To</label><input type="text" id="to" placeholder="YYYY" inputmode="numeric"></div>
      </div>
      <p class="hint">A document is kept if <b>any</b> date written in its opening text falls in
         the range. Many documents state more than one — a letter often names a period end as
         well as its own date — and which one is the document's own date is not something this
         page can tell. Sorting by date places only the documents that state one certain date;
         the rest follow, and the page says how many.</p>
      <label class="check" style="margin-top:10px">
        <input type="checkbox" id="undated" checked>
        <span>Include documents with no stated date. Their only date is the file timestamp,
              which is when the file was last written, not when the document was written.</span>
      </label>
    </fieldset>

    <fieldset>
      <legend>Documents</legend>
      <input type="text" id="docfilter" placeholder="Filter file names" autocomplete="off">
      <div class="acts" style="margin:8px 0 10px">
        <button class="link" id="alldocs">Select all</button>
        <button class="link" id="nodocs">Clear all</button>
      </div>
      <div class="doclist" id="doclist"></div>
    </fieldset>
  </aside>

  <main>
    <p class="printonly" id="printq"></p>
    <div class="resulthead" id="rhead"></div>
    <div id="results"></div>
    <div class="acts" style="margin-top:20px"><button class="link" id="more">Show more results</button></div>
  </main>
</div>

<footer class="foot">
  <p><b>This file contains the text of every document indexed.</b> Anyone who opens it can read
     every passage in the archive, including passages they would not find by searching. Treat this
     file as being exactly as confidential as the archive itself.</p>
  <p>Every result shows the source file, the location within it, and the passage as written.
     Passages are reproduced verbatim and are not edited, summarised or corrected. A document with
     no stated date is marked as such: the timestamp shown for it is the file's, not the document's.
     __UNREADLINE__</p>
  <p>Built __BUILT__. Works offline. Stores nothing on this machine and sends nothing anywhere.</p>
</footer>
</div>
</div>
<script>
__JS__
</script>
</body>
</html>
"""
