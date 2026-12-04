(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("bench-data").textContent);
  var GROUPS = Object.keys(D.groups);
  var SHAPES = { cpqd: "diamond", open: "triangle" };
  var DS = D.datasets.map(function (d) { return d.id; });
  var PUBLIC = D.datasets.filter(function (d) { return !d.private; }).map(function (d) { return d.id; });
  var PRIVATE = D.datasets.filter(function (d) { return d.private; }).map(function (d) { return d.id; });
  var state = { ds: DS[0] };
  var byId = {}, dsById = {};
  D.models.forEach(function (m) { byId[m.id] = m; });
  D.datasets.forEach(function (d) { dsById[d.id] = d; });
  var AGG = [];
  function addAgg(id, name, sets) {
    if (sets.length < 2) return;
    var out = {}, hours = 0, n = 0;
    sets.forEach(function (ds) { hours += dsById[ds].hours; n += dsById[ds].n; });
    D.models.forEach(function (m) {
      var rs = sets.map(function (ds) { return D.results[ds][m.id]; });
      if (rs.some(function (r) { return !r; })) return;
      var o = { wer_ci_lo: null, wer_ci_hi: null, hardware: rs[0].hardware };
      ["wer", "sub", "del", "ins", "cer"].forEach(function (k) {
        o[k] = rs.reduce(function (a, r) { return a + r[k]; }, 0) / rs.length;
      });
      var t = 0;
      rs.forEach(function (r, i) { t += r.rtf * dsById[sets[i]].hours; });
      o.rtf = t / hours;
      out[m.id] = o;
    });
    D.results[id] = out;
    dsById[id] = { id: id, name: name, n: n, hours: hours, agg: true, sets: sets };
    AGG.push(id);
  }
  addAgg("_public", "Public sets (mean)", PUBLIC);
  addAgg("_private", "Call center (mean)", PRIVATE);
  state.ds = AGG[0] || DS[0];

  // ---------- helpers ----------
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fmt(x, nd) { return x == null || isNaN(x) ? "&ndash;" : Number(x).toFixed(nd == null ? 2 : nd); }
  function fmtRtf(x) { return x == null ? "&ndash;" : (x < 0.01 ? x.toFixed(4) : x < 1 ? x.toFixed(3) : x.toFixed(2)); }
  function gcolor(g) { return "var(--g-" + (SHAPES[g] ? g : "cpqd") + ")"; }
  function sw(g) { return '<span class="sw" style="background:' + gcolor(g) + '"></span>'; }
  function res(ds, id) { var r = D.results[ds]; return r && r[id] ? r[id] : null; }
  function served(id) { return /-ws$/.test(byId[id].hardware || ""); }
  function mean(id, sets) {
    var v = sets.map(function (ds) { var r = res(ds, id); return r ? r.wer : null; });
    if (!v.length || v.some(function (x) { return x == null; })) return null;
    return v.reduce(function (a, b) { return a + b; }, 0) / v.length;
  }
  function sortedModels() {
    return D.models.slice().sort(function (a, b) {
      var ga = GROUPS.indexOf(a.group), gb = GROUPS.indexOf(b.group);
      if (ga !== gb) return ga - gb;
      return (mean(a.id, PUBLIC) || 999) - (mean(b.id, PUBLIC) || 999);
    });
  }
  function bestBy(fn) {
    return D.models.filter(function (m) { return fn(m.id) != null; })
      .sort(function (a, b) { return fn(a.id) - fn(b.id); })[0];
  }

  // ---------- tooltip (shared) ----------
  var tip = document.createElement("div");
  tip.className = "tip";
  tip.style.position = "fixed";
  document.body.appendChild(tip);
  document.addEventListener("mouseover", function (e) {
    var t = e.target.closest && e.target.closest("[data-tip]");
    if (!t) { tip.style.opacity = 0; return; }
    tip.innerHTML = t.getAttribute("data-tip");
    tip.style.opacity = 1;
  });
  document.addEventListener("mousemove", function (e) {
    if (tip.style.opacity === "0") return;
    var x = e.clientX + 14, y = e.clientY + 14, w = tip.offsetWidth, h = tip.offsetHeight;
    if (x + w > innerWidth - 8) x = e.clientX - w - 14;
    if (y + h > innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  });

  // ---------- TL;DR + KPI tiles ----------
  function renderSummary() {
    var box = $("#tldr-box");
    if (!box.textContent.trim()) {
      box.classList.add("pending");
      box.innerHTML = D.models.length + " models on " + PUBLIC.length + " public and " + PRIVATE.length +
        " private test sets, all scored with the same normalization and timed on the same CPU server.";
    }
    var tiles = [];
    function tile(label, m, value, unit, sub) {
      if (!m) return;
      tiles.push('<div class="kpi"><div class="kpi-label">' + label + '</div><div class="kpi-value">' + value +
        '<span style="font-size:.9rem;font-weight:600"> ' + unit + '</span></div><div class="kpi-sub">' + sw(m.group) + esc(m.name) +
        (sub ? "<br>" + sub : "") + "</div></div>");
    }
    var pub = function (id) { return mean(id, PUBLIC); }, cc = function (id) { return mean(id, PRIVATE); };
    var bp = bestBy(pub), bc = bestBy(cc);
    tile("Best on public sets", bp, bp && fmt(pub(bp.id), 1), "% WER", "mean of " + PUBLIC.length + " test sets");
    if (PRIVATE.length) tile("Best on call center", bc, bc && fmt(cc(bc.id), 1), "% WER", "mean of " + PRIVATE.length + " private test sets");
    var rtfPub = function (id) {
      if (served(id)) return null;
      var v = PUBLIC.map(function (ds) { var r = res(ds, id); return r ? r.rtf : null; });
      return v.some(function (x) { return x == null; }) ? null : v.reduce(function (a, b) { return a + b; }, 0) / v.length;
    };
    var fast = bestBy(rtfPub);
    tile("Fastest", fast, fast && fmtRtf(rtfPub(fast.id)), "RTF", "mean over public sets, CPU");
    $("#kpis").innerHTML = tiles.join("");
  }

  // ---------- heat table: models x test sets ----------
  var RAMP = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b"];
  function heatColor(v) {
    if (v == null) return ["var(--panel)", "var(--ink-3)"];
    var i = Math.max(0, Math.min(RAMP.length - 1, Math.round(v / 40 * (RAMP.length - 1))));
    return [RAMP[i], i >= 6 ? "#ffffff" : "#1a1a2e"];
  }
  function heatCell(m, label, r, v, cls, extra) {
    var col = heatColor(v);
    return '<td class="v' + (cls ? " " + cls : "") + '" style="background:' + col[0] + ";color:" + col[1] + '" data-tip="' +
      esc("<b>" + esc(m.name) + "</b>" + esc(label) + ": " + fmt(v) + "% WER" + (extra || "")) + '">' + fmt(v, 1) + "</td>";
  }
  function renderHeat() {
    var h = '<thead><tr><th rowspan="2">Model</th><th colspan="' + (PUBLIC.length + 1) + '">Public</th>' +
      (PRIVATE.length ? '<th colspan="' + (PRIVATE.length + 1) + '" class="sep">Call center (private)</th>' : "") + "</tr><tr>";
    function th(d, cls) { return '<th class="' + (cls || "") + '">' + esc(d.name) + '<span class="dim">' + fmt(d.hours, 1) + " h</span></th>"; }
    PUBLIC.forEach(function (ds) { h += th(dsById[ds]); });
    h += '<th class="mean">Mean</th>';
    PRIVATE.forEach(function (ds, i) { h += th(dsById[ds], i === 0 ? "sep" : ""); });
    if (PRIVATE.length) h += '<th class="mean">Mean</th>';
    h += "</tr></thead><tbody>";
    var rows = sortedModels();
    GROUPS.forEach(function (g) {
      var ms = rows.filter(function (m) { return m.group === g; });
      if (!ms.length) return;
      h += '<tr class="group-hdr"><th colspan="' + (DS.length + 3) + '">' + sw(g) + " " + esc(D.groups[g]) + "</th></tr>";
      ms.forEach(function (m) {
        h += "<tr><td>" + esc(m.name) + (served(m.id) ? ' <span class="tag" data-tip="Served by the CPqD ASR Server over WebSocket">server</span>' : "") + "</td>";
        PUBLIC.forEach(function (ds) {
          var r = res(ds, m.id);
          h += heatCell(m, dsById[ds].name, r, r && r.wer, "", r ? "<br>95% CI " + fmt(r.wer_ci_lo) + "&ndash;" + fmt(r.wer_ci_hi) : "");
        });
        h += heatCell(m, "Mean of public sets", null, mean(m.id, PUBLIC), "mean");
        PRIVATE.forEach(function (ds, i) {
          var r = res(ds, m.id);
          h += heatCell(m, dsById[ds].name, r, r && r.wer, i === 0 ? "sep" : "", r ? "<br>95% CI " + fmt(r.wer_ci_lo) + "&ndash;" + fmt(r.wer_ci_hi) : "");
        });
        if (PRIVATE.length) h += heatCell(m, "Mean of call-center sets", null, mean(m.id, PRIVATE), "mean");
        h += "</tr>";
      });
    });
    $("#heat-table").innerHTML = h + "</tbody>";
    $("#heat-caption").innerHTML = "Rows sorted by mean WER on the public sets within each group. <em>Mean</em> is the unweighted " +
      "average over the test sets of that block. <span class=\"tag\">server</span> marks models served by the CPqD ASR Server.";
  }

  // ---------- scatter: WER vs RTF on one test set ----------
  function shapePath(kind, x, y, s) {
    if (kind === "diamond") return "M" + x + "," + (y - s * 1.25) + "L" + (x + s * 1.25) + "," + y + "L" + x + "," + (y + s * 1.25) + "L" + (x - s * 1.25) + "," + y + "Z";
    return "M" + x + "," + (y - s * 1.2) + "L" + (x + s * 1.1) + "," + (y + s * .8) + "L" + (x - s * 1.1) + "," + (y + s * .8) + "Z";
  }
  function renderScatter() {
    var el = $("#scatter"), ds = state.ds;
    $("#scatter-legend").innerHTML = GROUPS.map(function (g) {
      return '<span><svg width="12" height="12" viewBox="-6 -6 12 12"><path d="' + shapePath(SHAPES[g], 0, 0, 4.2) + '" fill="' + gcolor(g) + '"/></svg>' + esc(D.groups[g]) + "</span>";
    }).join("") + '<span><svg width="12" height="12" viewBox="-6 -6 12 12"><path d="' + shapePath("diamond", 0, 0, 3.6) +
      '" fill="var(--surface)" stroke="var(--g-cpqd)" stroke-width="1.8"/></svg>Served by the CPqD ASR Server (RTF includes the protocol)</span>';
    var pts = D.models.filter(function (m) { var r = res(ds, m.id); return r && r.rtf > 0; }).map(function (m) {
      var r = res(ds, m.id); return { m: m, x: r.rtf, y: r.wer, r: r };
    });
    if (!pts.length) { el.innerHTML = '<div class="empty-chart">No timings for this test set.</div>'; return; }

    var W = 820, H = 400, ml = 52, mr = 24, mt = 14, mb = 46;
    var xs = pts.map(function (p) { return p.x; }), ys = pts.map(function (p) { return p.y; });
    var lx0 = Math.log10(Math.min.apply(null, xs)) - 0.2, lx1 = Math.log10(Math.max.apply(null, xs)) + 0.2;
    var ymax = Math.max.apply(null, ys) * 1.15, ystep = ymax > 60 ? 20 : ymax > 25 ? 10 : ymax > 10 ? 5 : 2;
    ymax = Math.ceil(ymax / ystep) * ystep;
    function X(v) { return ml + (Math.log10(v) - lx0) / (lx1 - lx0) * (W - ml - mr); }
    function Y(v) { return mt + (1 - v / ymax) * (H - mt - mb); }

    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Scatter plot of WER against real-time factor on ' + esc(dsById[ds].name) + '">';
    for (var t = 0; t <= ymax + 1e-9; t += ystep) {
      s += '<line x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="var(--grid)" stroke-width="1"/>' +
        '<text x="' + (ml - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end" font-size="11" fill="var(--ink-3)">' + t + "</text>";
    }
    [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5].forEach(function (v) {
      var lv = Math.log10(v);
      if (lv < lx0 || lv > lx1) return;
      s += '<line x1="' + X(v) + '" x2="' + X(v) + '" y1="' + mt + '" y2="' + (H - mb) + '" stroke="var(--grid)" stroke-width="1"/>' +
        '<text x="' + X(v) + '" y="' + (H - mb + 17) + '" text-anchor="middle" font-size="11" fill="var(--ink-3)">' + v + "</text>";
    });
    if (lx0 < 0 && lx1 > 0) {
      s += '<line x1="' + X(1) + '" x2="' + X(1) + '" y1="' + mt + '" y2="' + (H - mb) + '" stroke="var(--axis)" stroke-width="1" stroke-dasharray="3 3"/>' +
        '<text x="' + (X(1) + 5) + '" y="' + (mt + 11) + '" font-size="11" fill="var(--ink-3)">real time</text>';
    }
    s += '<line x1="' + ml + '" x2="' + (W - mr) + '" y1="' + (H - mb) + '" y2="' + (H - mb) + '" stroke="var(--axis)" stroke-width="1"/>';
    s += '<text x="' + ((ml + W - mr) / 2) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="12" fill="var(--ink-2)">RTF (log scale) &mdash; faster &larr;</text>';
    s += '<text transform="translate(14 ' + ((mt + H - mb) / 2) + ') rotate(-90)" text-anchor="middle" font-size="12" fill="var(--ink-2)">Corpus WER %</text>';

    var placed = [], labels = "";
    pts.forEach(function (p) {
      var x = X(p.x), y = Y(p.y), size = p.m.group === "cpqd" ? 6.5 : 6, srv = served(p.m.id);
      var tipHtml = "<b>" + esc(p.m.name) + "</b>WER " + fmt(p.r.wer) + "%" + (p.r.wer_ci_lo != null ? " (CI " + fmt(p.r.wer_ci_lo) + "&ndash;" + fmt(p.r.wer_ci_hi) + ")" : " (mean)") +
        "<br>RTF " + fmtRtf(p.x) + (srv ? "<br>served over WebSocket" : "");
      s += '<g data-tip="' + esc(tipHtml) + '" style="cursor:default"><circle cx="' + x + '" cy="' + y + '" r="13" fill="transparent"/>' +
        '<path d="' + shapePath(SHAPES[p.m.group] || "diamond", x, y, size) + '" fill="' + (srv ? "var(--surface)" : gcolor(p.m.group)) +
        '" stroke="' + (srv ? gcolor(p.m.group) : "var(--surface)") + '" stroke-width="2"/></g>';
      var tw = p.m.name.length * 6.1 + 4, th = 13;
      var cands = [[x + 11, y + 4, "start"], [x - 11, y + 4, "end"], [x, y - 13, "middle"], [x, y + 21, "middle"]];
      for (var i = 0; i < cands.length; i++) {
        var c = cands[i], lx = c[2] === "start" ? c[0] : c[2] === "end" ? c[0] - tw : c[0] - tw / 2, ly = c[1] - th + 3;
        var box = [lx, ly, lx + tw, ly + th];
        if (box[0] < ml || box[2] > W - mr || box[1] < 0 || box[3] > H - mb) continue;
        var hit = placed.some(function (b) { return !(box[2] < b[0] || box[0] > b[2] || box[3] < b[1] || box[1] > b[3]); }) ||
          pts.some(function (q) { var qx = X(q.x), qy = Y(q.y); return q !== p && qx > box[0] - 4 && qx < box[2] + 4 && qy > box[1] - 4 && qy < box[3] + 4; });
        if (hit) continue;
        placed.push(box);
        labels += '<text x="' + c[0] + '" y="' + c[1] + '" text-anchor="' + c[2] + '" font-size="11" fill="var(--ink' + (p.m.group === "cpqd" ? "" : "-2") +
          ')"' + (p.m.group === "cpqd" ? ' font-weight="700"' : "") + ">" + esc(p.m.name) + "</text>";
        break;
      }
    });
    el.innerHTML = s + labels + "</svg>";
    var d = dsById[ds];
    if (d.agg) {
      $("#scatter-caption").innerHTML = esc(d.name) + ": WER is the unweighted mean over " + d.sets.map(function (x) { return esc(dsById[x].name); }).join(", ") +
        "; RTF is total processing time / total audio over the same sets (" + fmt(d.hours, 2) + " h). Machine: one Intel Xeon Platinum 8259CL (4 cores, 32 GB), 4 threads per model. Hover a point for exact values.";
      return;
    }
    $("#scatter-caption").innerHTML = esc(d.name) + ": " + d.n.toLocaleString("en") + " utterances, " + fmt(d.hours, 2) + " h" +
      (d.private ? " (private)" : "") + ". RTF measured over the whole test set on one Intel Xeon Platinum 8259CL (4 cores, 32 GB), 4 threads per model. Hover a point for exact values.";
  }

  // ---------- error breakdown for the selected test set ----------
  function renderErrors() {
    var ds = state.ds, d = dsById[ds];
    var rows = D.models.filter(function (m) { return res(ds, m.id); })
      .sort(function (a, b) { return res(ds, a.id).wer - res(ds, b.id).wer; });
    var maxW = Math.max.apply(null, rows.map(function (m) { return res(ds, m.id).wer; }).concat([10]));
    var h = "<thead><tr><th>Model &mdash; " + esc(d.name) + "</th><th>WER %</th><th>95% CI</th><th>Substitutions</th><th>Deletions</th><th>Insertions</th><th>CER %</th><th>RTF</th></tr></thead><tbody>";
    rows.forEach(function (m) {
      var r = res(ds, m.id), pct = 100 * r.wer / maxW;
      h += '<tr class="' + (m.group === "cpqd" ? "cpqd" : "") + '"><td>' + sw(m.group) + " " + esc(m.name) + "</td>" +
        '<td><div class="bar-cell"><b>' + fmt(r.wer) + '</b><span class="bar-track"><span class="bar-fill" style="width:' + pct.toFixed(1) +
        "%;background:" + gcolor(m.group) + '"></span></span></div></td>' +
        '<td class="dim">' + (r.wer_ci_lo == null ? "&ndash;" : fmt(r.wer_ci_lo) + "&ndash;" + fmt(r.wer_ci_hi)) + "</td><td>" + fmt(r.sub) + "</td><td>" + fmt(r.del) +
        "</td><td>" + fmt(r.ins) + "</td><td>" + fmt(r.cer) + "</td><td>" + fmtRtf(r.rtf) + (served(m.id) ? "*" : "") + "</td></tr>";
    });
    $("#err-table").innerHTML = h + "</tbody>";
  }

  // ---------- static sections ----------
  function renderDatasets() {
    var h = '<thead><tr><th>Test set</th><th style="text-align:left">Speech</th><th>Audio</th><th>Utterances</th><th>Hours</th><th style="text-align:left">Published</th></tr></thead><tbody>';
    D.datasets.forEach(function (d) {
      h += "<tr><td>" + esc(d.name) + '</td><td style="text-align:left">' + esc(d.style) + "</td><td>" + esc(d.rate) + "</td><td>" +
        d.n.toLocaleString("en") + "</td><td>" + fmt(d.hours, 2) + '</td><td style="text-align:left">' +
        (d.private ? "aggregated numbers only" : "per-utterance hypotheses and timings") + "</td></tr>";
    });
    $("#ds-table").innerHTML = h + "</tbody>";
    if (PRIVATE.length && D.callcenter_description) $("#cc-note").innerHTML = "<strong>Call-center sets.</strong> " + esc(D.callcenter_description);
    else $("#cc-note").style.display = "none";
    var failed = 0;
    DS.forEach(function (ds) { Object.keys(D.results[ds]).forEach(function (id) { failed += D.results[ds][id].failed || 0; }); });
    $("#fail-note").textContent = failed ? failed + " utterances failed across the published runs." : "None of the published runs has a failed utterance.";
  }
  function renderDownloads() {
    var repo = $(".btn-row a").getAttribute("href");
    $("#downloads-list").innerHTML = '<a href="data/results.csv" download>results.csv</a>' +
      '<a href="' + repo + '/tree/main/results/hypotheses" target="_blank" rel="noopener">results/hypotheses/ (per-utterance outputs)</a>' +
      '<a href="' + repo + '/tree/main/results/tables" target="_blank" rel="noopener">results/tables/ (all metrics)</a>';
  }

  // ---------- controls ----------
  var tabs = $("#ds-tabs");
  AGG.concat(DS).forEach(function (id) {
    var d = dsById[id];
    tabs.insertAdjacentHTML("beforeend", '<button type="button" class="seg" data-ds="' + esc(d.id) + '">' + esc(d.name) + "</button>" + (id === AGG[AGG.length - 1] ? '<span class="seg-sep"></span>' : ""));
  });
  function syncButtons() { $$("[data-ds]").forEach(function (b) { b.classList.toggle("on", b.getAttribute("data-ds") === state.ds); }); }
  function renderSelected() { syncButtons(); renderScatter(); renderErrors(); }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-ds]");
    if (!b) return;
    state.ds = b.getAttribute("data-ds");
    renderSelected();
  });

  // outline scroll-spy
  var links = $$(".outline a");
  function spy() {
    var cur = links[0];
    links.forEach(function (a) { var t = document.getElementById(a.getAttribute("href").slice(1)); if (t && t.getBoundingClientRect().top < 140) cur = a; });
    links.forEach(function (a) { a.classList.toggle("on", a === cur); });
  }
  addEventListener("scroll", function () { requestAnimationFrame(spy); }, { passive: true });

  renderSummary(); renderHeat(); renderDatasets(); renderDownloads(); renderSelected(); spy();
})();
