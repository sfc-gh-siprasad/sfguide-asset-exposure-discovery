// Hosted no-install example. All numbers come from data.js, built from the app's Sample-mode code.
(function () {
  "use strict";
  var D = window.AED_DATA;
  var BY = {}; D.assets.forEach(function (a) { BY[a.host] = a; });
  var GAPS = D.assets.filter(function (a) { return a.status !== "Managed"; });
  var COLOR = { "Dangling DNS": "var(--s-dangling)", "Shadow IT": "var(--s-shadow)", "Ownership gap": "var(--s-gap)",
                "Unprotected": "var(--s-unprot)", "Managed": "var(--s-managed)" };
  var TITLES = { overview: ["Exposure overview", "Every internet-facing name, matched across scan, DNS, WAF, cloud and inventory records"],
                 queue: ["Gap queue", "Every asset that needs action, most severe first"],
                 detail: ["Asset detail", "The evidence trail across six sources, and who should own the fix"] };
  var STEPS = ["Reading the evidence from EXPOSURE_INVENTORY", "Ranking applications by AI_EMBED similarity to the evidence",
               "Choosing an owner with Cortex AI_COMPLETE"];
  var selHost = GAPS[0].host, run = 0, decisions = [];

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function svg(tag, attrs) {
    var n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function pill(s) { var p = el("span", { class: "pill" }, s); p.style.setProperty("--c", COLOR[s]); return p; }
  function count(s) { return D.assets.filter(function (a) { return a.status === s; }).length; }
  function kpis(target, items) {
    target.textContent = "";
    items.forEach(function (k) {
      var c = el("div", { class: "kpi" }); c.appendChild(el("span", {}, k[0])); c.appendChild(el("strong", {}, k[1]));
      target.appendChild(c);
    });
  }
  function table(t, cols, rows) {
    t.textContent = "";
    var tr = el("tr");
    cols.forEach(function (c) { tr.appendChild(el("th", c.num ? { class: "num", scope: "col" } : { scope: "col" }, c.label)); });
    var th = el("thead"); th.appendChild(tr); t.appendChild(th);
    var tb = el("tbody");
    rows.forEach(function (r) {
      var row = el("tr");
      cols.forEach(function (c) {
        var td = el("td", c.num ? { class: "num" } : (c.cls ? { class: c.cls } : {}));
        if (c.render) c.render(td, r); else td.textContent = r[c.key] === null || r[c.key] === undefined ? "" : r[c.key];
        row.appendChild(td);
      });
      tb.appendChild(row);
    });
    t.appendChild(tb);
  }
  function hostLink(td, r) {
    var b = el("button", { class: "linkbtn", type: "button", "aria-label": "Open " + r.host + " in Asset detail" }, r.host);
    b.addEventListener("click", function () { selHost = r.host; show("detail"); document.getElementById("pick-asset").focus(); });
    td.appendChild(b);
  }
  function sev(td, r) {
    td.appendChild(document.createTextNode(r.severity));
    var m = el("span", { class: "sev", "aria-hidden": "true" }), b = el("b"); b.style.width = r.severity + "%"; m.appendChild(b); td.appendChild(m);
  }

  // ---------- overview ----------
  function renderOverview() {
    var need = D.assets.filter(function (a) { return D.needsOwner.indexOf(a.status) >= 0; }).length;
    var k = document.getElementById("kpis"); k.className = "kpis five";
    kpis(k, [["Internet-facing assets", String(D.assets.length)],
             ["Fully managed", Math.round(100 * count("Managed") / D.assets.length) + "%"],
             ["Need an owner", String(need)], ["Dangling DNS", String(count("Dangling DNS"))],
             ["Owned but unprotected", String(count("Unprotected"))]]);
    // Stacked bars: gaps by business unit.
    var bu = {};
    GAPS.forEach(function (a) { bu[a.business_unit] = bu[a.business_unit] || {}; bu[a.business_unit][a.status] = (bu[a.business_unit][a.status] || 0) + 1; });
    var units = Object.keys(bu).map(function (u) { var t = 0; Object.keys(bu[u]).forEach(function (s) { t += bu[u][s]; }); return { u: u, t: t }; })
      .sort(function (a, b) { return b.t - a.t || (a.u < b.u ? -1 : 1); });
    // Draw at the container's real width so the 12px labels stay 12px on a phone (no viewBox scaling).
    var c = document.getElementById("chart-bu");
    var W = Math.max(280, Math.floor(c.clientWidth || 560)), rowH = 30, max = units[0].t, st = D.statuses.slice(0, 4);
    var desc = units.map(function (x) { return x.u + " " + x.t; }).join(", ");
    var s = svg("svg", { viewBox: "0 0 " + W + " " + (units.length * rowH + 8), width: W, height: units.length * rowH + 8, role: "img", "aria-label": "Assets with a gap by business unit: " + desc });
    c.textContent = ""; c.appendChild(s);
    // Size the label column from the longest label as rendered, so no name is clipped at any width.
    var labels = units.map(function (x) { var t = svg("text", { x: 0, y: 0 }); t.textContent = x.u; s.appendChild(t); return t; });
    var longest = Math.max.apply(null, labels.map(function (t) { return t.getComputedTextLength(); }));
    labels.forEach(function (t) { s.removeChild(t); });
    var L = Math.ceil(longest) + 14;
    units.forEach(function (x, i) {
      var y = 4 + i * rowH, off = L;
      var t = svg("text", { x: L - 8, y: y + 18, "text-anchor": "end" }); t.textContent = x.u; s.appendChild(t);
      st.forEach(function (stat) {
        var n = bu[x.u][stat] || 0; if (!n) return;
        var w = (W - L - 40) * n / max;
        var r = svg("rect", { x: off, y: y + 6, width: w, height: rowH - 12, fill: COLOR[stat] });
        var tt = svg("title"); tt.textContent = x.u + ": " + n + " " + stat; r.appendChild(tt); s.appendChild(r); off += w;
      });
      var n2 = svg("text", { x: off + 6, y: y + 18 }); n2.textContent = x.t; s.appendChild(n2);
    });
    var lg = document.getElementById("legend"); lg.textContent = "";
    st.forEach(function (stat) { var sp = el("span"); var i = el("i"); i.style.background = COLOR[stat]; sp.appendChild(i); sp.appendChild(document.createTextNode(stat)); lg.appendChild(sp); });
    var ul = document.getElementById("status-list"); ul.textContent = "";
    D.statuses.forEach(function (stat) {
      var li = el("li"); li.appendChild(pill(stat)); li.appendChild(el("strong", {}, String(count(stat))));
      li.appendChild(el("small", {}, D.help[stat])); ul.appendChild(li);
    });
    var srcs = [["in_scan", "External scan"], ["in_dns", "Public DNS"], ["in_cmdb", "Inventory (CMDB)"], ["in_cloud", "Running cloud resource"], ["on_waf", "WAF"]];
    var cols = [{ key: "s", label: "Status", render: function (td, r) { td.appendChild(pill(r.s)); } }, { key: "n", label: "Assets", num: true }];
    srcs.forEach(function (x) {
      cols.push({ key: x[0], label: x[1], render: function (td, r) {
        var v = r[x[0]], m = el("span", { class: "meter", "aria-hidden": "true" }), b = el("b"); b.style.width = v + "%"; m.appendChild(b);
        td.appendChild(m); td.appendChild(document.createTextNode(v + "%")); } });
    });
    table(document.getElementById("coverage"), cols, D.statuses.map(function (stat) {
      var a = D.assets.filter(function (x) { return x.status === stat; }), r = { s: stat, n: a.length };
      srcs.forEach(function (x) { r[x[0]] = a.length ? Math.round(100 * a.filter(function (y) { return y[x[0]]; }).length / a.length) : 0; });
      return r;
    }));
    table(document.getElementById("top"), [{ key: "status", label: "Status", render: function (td, r) { td.appendChild(pill(r.status)); } },
      { key: "host", label: "Hostname", render: hostLink }, { key: "severity", label: "Severity", render: sev }, { key: "hosting", label: "Hosting" }],
      GAPS.slice(0, 6));
  }

  // ---------- queue ----------
  var fs = document.getElementById("f-status"), fh = document.getElementById("f-hosting"), fq = document.getElementById("f-search");
  D.statuses.slice(0, 4).forEach(function (s) { fs.appendChild(el("option", { value: s }, s)); });
  Array.from(new Set(GAPS.map(function (a) { return a.hosting; }))).sort().forEach(function (h) { fh.appendChild(el("option", { value: h }, h)); });
  [fs, fh].forEach(function (x) { x.addEventListener("change", renderQueue); });
  fq.addEventListener("input", renderQueue);
  function renderQueue() {
    var q = fq.value.trim().toLowerCase();
    var rows = GAPS.filter(function (a) { return (!fs.value || a.status === fs.value) && (!fh.value || a.hosting === fh.value) && (!q || a.host.indexOf(q) >= 0); });
    kpis(document.getElementById("q-kpis"), [["In view", String(rows.length)],
      ["Need an owner", String(rows.filter(function (a) { return D.needsOwner.indexOf(a.status) >= 0; }).length)],
      ["Risky open ports", String(rows.filter(function (a) { return a.risky_ports; }).length)],
      ["End-of-life technology", String(rows.filter(function (a) { return /end of life/i.test(a.technology); }).length)]]);
    document.getElementById("q-status").textContent = rows.length + " gaps in view.";
    table(document.getElementById("q-table"), [{ key: "severity", label: "Severity", render: sev },
      { key: "status", label: "Status", render: function (td, r) { td.appendChild(pill(r.status)); } },
      { key: "host", label: "Hostname", render: hostLink }, { key: "seen", label: "Seen by" }, { key: "hosting", label: "Hosting" },
      { key: "owner", label: "Owner (inventory)" }, { key: "risky_ports", label: "Risky ports", cls: "mono" },
      { key: "technology", label: "Technology" }],
      rows.map(function (a) {
        var seen = [["in_scan", "Scan"], ["in_dns", "DNS"], ["in_cmdb", "CMDB"], ["in_cloud", "Cloud"], ["on_waf", "WAF"]]
          .filter(function (x) { return a[x[0]]; }).map(function (x) { return x[1]; }).join(" · ");
        return Object.assign({}, a, { owner: a.owner_team || "Unknown", seen: seen });
      }));
  }

  // ---------- detail ----------
  var pa = document.getElementById("pick-asset"), team = document.getElementById("d-team");
  D.assets.forEach(function (a) { pa.appendChild(el("option", { value: a.host }, a.host + "  ·  " + a.status)); });
  D.teams.forEach(function (t) { team.appendChild(el("option", { value: t }, t)); });
  pa.addEventListener("change", function () { selHost = pa.value; renderDetail(); });
  function renderDetail() {
    var r = BY[selHost]; pa.value = selHost; run++;
    kpis(document.getElementById("d-kpis"), [["Status", r.status], ["Severity", String(r.severity)], ["Hosting", r.hosting],
      ["Owner in inventory", r.owner_team || "None"]]);
    var h = document.getElementById("d-help"); h.textContent = ""; h.appendChild(pill(r.status)); h.appendChild(document.createTextNode(" " + D.help[r.status]));
    function yes(v) { return v ? "Yes" : "No"; }
    table(document.getElementById("trail"), [{ key: "s", label: "Source" }, { key: "y", label: "Sees it" }, { key: "r", label: "Record" }], [
      { s: "External scan", y: yes(r.in_scan), r: r.in_scan ? r.ip + " · ports " + r.open_ports + " · “" + r.http_title + "” · " + r.technology + (r.cert_org ? " · certificate: " + r.cert_org : "") : "Not seen" },
      { s: "Public DNS", y: yes(r.in_dns), r: r.in_dns ? r.dns_type + " → " + r.dns_target : "No record" },
      { s: "Inventory (CMDB)", y: yes(r.in_cmdb), r: r.in_cmdb ? r.ci_id + " · " + r.business_service + " · " + r.owner_team + " (matched by " + r.cmdb_matched_by + ")" : "No record by hostname or IP" },
      { s: "Cloud", y: yes(r.in_cloud), r: r.resource_id ? r.resource_id + " · " + r.cloud + " " + r.cloud_account + " · " + r.cloud_state + " · tags app=" + (r.tag_app || "–") + ", owner=" + (r.tag_owner || "–") : "No matching resource" },
      { s: "WAF", y: yes(r.on_waf), r: r.on_waf ? "Protected" : (r.web ? "Serves web traffic without the WAF" : "Not listed") }]);
    var parts = r.parts.map(function (p) { return { reason: p[0], points: p[1] }; });
    table(document.getElementById("parts"), [{ key: "reason", label: "Reason" }, { key: "points", label: "Points", num: true }],
      parts.length ? parts : [{ reason: "Managed assets carry no severity.", points: "" }]);
    var needs = D.needsOwner.indexOf(r.status) >= 0, btn = document.getElementById("suggest"), out = document.getElementById("suggestion");
    document.getElementById("owner-h").textContent = needs ? "Suggested owner" : "Recommended action";
    btn.hidden = !needs; btn.removeAttribute("aria-disabled");
    document.getElementById("s-steps").hidden = true; document.getElementById("s-hint").hidden = !needs; out.textContent = "";
    if (!needs) {
      var p = el("p");
      if (r.status === "Unprotected") { p.appendChild(document.createTextNode("Ask ")); p.appendChild(el("strong", {}, r.owner_team)); p.appendChild(document.createTextNode(" to put " + r.host + " behind the WAF, or confirm why it can't be.")); }
      else { p.appendChild(document.createTextNode("Managed by ")); p.appendChild(el("strong", {}, r.owner_team)); p.appendChild(document.createTextNode(". No action needed.")); }
      out.appendChild(p);
    }
    team.value = r.owner_team && D.teams.indexOf(r.owner_team) >= 0 ? r.owner_team : D.teams[0];
    renderDecisions();
  }
  document.getElementById("suggest").addEventListener("click", function () {
    var btn = this, r = BY[selHost];
    if (btn.getAttribute("aria-disabled") === "true") return;
    var mine = ++run, out = document.getElementById("suggestion"), list = document.getElementById("s-steps");
    // aria-disabled instead of disabled, so keyboard focus stays on the button.
    btn.setAttribute("aria-disabled", "true"); out.textContent = ""; document.getElementById("s-hint").hidden = true;
    out.appendChild(el("div", { class: "skeleton" })); out.appendChild(el("div", { class: "skeleton" }));
    var total = 4000 + Math.random() * 4000, start = Date.now(), i = 0;
    list.textContent = ""; list.hidden = false;
    var items = STEPS.map(function (s) { var li = el("li", {}, s); list.appendChild(li); return li; });
    (function next() {
      if (mine !== run) return;  // the reader moved to another asset
      if (i > 0) items[i - 1].className = "done";
      if (i === items.length) {
        var sg = D.suggestions[r.host];
        out.textContent = "";
        out.appendChild(el("span", { class: "badge warn" }, "Sample AI response · " + ((Date.now() - start) / 1000).toFixed(1) + " s (simulated)"));
        out.appendChild(el("p", { class: "owner" }, sg.owner_team));
        out.appendChild(el("p", { class: "sub" }, "Application: " + sg.app_name + " · confidence: " + sg.confidence));
        out.appendChild(el("p", {}, sg.reason));
        out.appendChild(el("p", { class: "sub" }, "Candidates considered, most similar first: " +
          sg.candidates.map(function (c) { return c.app_name + " (" + c.owner_team + ")"; }).join("; ")));
        if (D.teams.indexOf(sg.owner_team) >= 0) team.value = sg.owner_team;
        btn.removeAttribute("aria-disabled"); return;
      }
      items[i].className = "doing"; i += 1; setTimeout(next, total / STEPS.length);
    })();
  });
  function renderDecisions() {
    var mine = decisions.filter(function (d) { return d.host === selHost; }), r = document.getElementById("recorded"); r.textContent = "";
    mine.forEach(function (d) {
      r.appendChild(el("div", { class: "ok" }, "Recorded " + d.decision + (d.team ? " → " + d.team : "") + " for " + d.host +
        " in this browser session. In Live mode the app writes it to OWNERSHIP_DECISIONS." + (d.note ? " Note: " + d.note : "")));
    });
  }
  document.getElementById("record").addEventListener("click", function () {
    var choice = document.querySelector("input[name=decision]:checked").value;
    decisions.unshift({ host: selHost, decision: choice, team: choice === "Dismiss" ? "" : team.value, note: document.getElementById("d-note").value.trim() });
    document.getElementById("d-note").value = "";
    renderDecisions();
  });

  // ---------- navigation ----------
  function show(id) {
    document.querySelectorAll(".page").forEach(function (p) { p.hidden = p.id !== id; });
    document.querySelectorAll(".nav").forEach(function (b) {
      var on = b.getAttribute("data-page") === id; b.classList.toggle("active", on);
      if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
    });
    document.getElementById("title").textContent = TITLES[id][0]; document.getElementById("subtitle").textContent = TITLES[id][1];
    if (id === "overview") renderOverview();
    if (id === "queue") renderQueue();
    if (id === "detail") renderDetail();
    // "#page=<id>" never matches an element id, so the browser doesn't jump past the header to the section.
    if (location.hash !== "#page=" + id) history.replaceState(null, "", "#page=" + id);
    window.scrollTo(0, 0);
  }
  document.querySelectorAll(".nav").forEach(function (b) { b.addEventListener("click", function () { show(b.getAttribute("data-page")); }); });
  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { if (!document.getElementById("overview").hidden) renderOverview(); }, 150);
  });
  var first = location.hash.replace(/^#(page=)?/, "");  // also accepts older #overview links
  show(TITLES[first] ? first : "overview");
  window.addEventListener("hashchange", function () {
    var id = location.hash.replace(/^#(page=)?/, "");
    if (TITLES[id]) show(id);
  });
  // Older #overview links still name an element; undo the browser's jump once the page has loaded.
  window.addEventListener("load", function () { window.scrollTo(0, 0); });
})();
