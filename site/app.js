/* app.js — static-site logic for the Spelling Suggestion Ranker demo.
   Mirrors src/spell_ranking.py: same recurrence, same tie-breaking. */

"use strict";

/* ---------- algorithms (port of spell_ranking.py) ---------- */

function levenshtein(a, b, damerau) {
  const m = a.length, n = b.length;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 0; i <= m; i++) dp[i][0] = i;
  for (let j = 0; j <= n; j++) dp[0][j] = j;

  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      if (a[i - 1] === b[j - 1]) {
        dp[i][j] = dp[i - 1][j - 1];
      } else {
        dp[i][j] = 1 + Math.min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1]);
      }
      if (damerau && i > 1 && j > 1 &&
          a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        dp[i][j] = Math.min(dp[i][j], dp[i - 2][j - 2] + 1);
      }
    }
  }
  return dp[m][n];
}

function bandedLevenshtein(a, b, threshold) {
  const m = a.length, n = b.length;
  if (Math.abs(m - n) > threshold) return null;
  const INF = Infinity;
  let prev = new Array(n + 1).fill(INF);

  for (let i = 0; i <= m; i++) {
    const curr = new Array(n + 1).fill(INF);
    const lo = Math.max(0, i - threshold);
    const hi = Math.min(n, i + threshold);
    for (let j = lo; j <= hi; j++) {
      if (i === 0 && j === 0) curr[j] = 0;
      else if (i === 0) curr[j] = j;
      else if (j === 0) curr[j] = i;
      else if (a[i - 1] === b[j - 1]) curr[j] = prev[j - 1];
      else curr[j] = 1 + Math.min(prev[j], curr[j - 1], prev[j - 1]);
    }
    prev = curr;
  }
  const result = prev[n];
  return (result === INF || result > threshold) ? null : result;
}

function rank(scored, topK) {
  scored.sort((x, y) => x[0] - y[0] || (x[1] < y[1] ? -1 : x[1] > y[1] ? 1 : 0));
  return scored.slice(0, topK).map(([d, w]) => [w, d]);
}

function fullDpRank(query, words, topK, damerau) {
  return rank(words.map(w => [levenshtein(query, w, damerau), w]), topK);
}

function lengthFilterRank(query, words, topK, threshold, damerau) {
  const scored = [];
  for (const w of words) {
    if (Math.abs(query.length - w.length) > threshold) continue;
    scored.push([levenshtein(query, w, damerau), w]);
  }
  return rank(scored, topK);
}

function bandedDpRank(query, words, topK, threshold) {
  const scored = [];
  for (const w of words) {
    const d = bandedLevenshtein(query, w, threshold);
    if (d !== null) scored.push([d, w]);
  }
  return rank(scored, topK);
}

/* ---------- live demo ---------- */

const WORDS = DICTIONARY.map(w => w.toLowerCase());
const $ = id => document.getElementById(id);

function timeIt(fn) {
  // warm-up + median of 3 for stable-ish numbers
  fn();
  const times = [];
  for (let i = 0; i < 3; i++) {
    const t0 = performance.now();
    fn();
    times.push(performance.now() - t0);
  }
  times.sort((a, b) => a - b);
  return times[1];
}

function renderList(el, results) {
  el.innerHTML = "";
  if (!results.length) {
    el.innerHTML = '<li class="empty">no candidates within threshold</li>';
    return;
  }
  results.forEach(([word, dist], i) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="rank">${i + 1}</span>` +
                   `<span class="word">${word}</span>` +
                   `<span class="dist">d=${dist}</span>`;
    el.appendChild(li);
  });
}

function runDemo() {
  const query = $("query").value.trim().toLowerCase();
  const topK = Math.max(1, Math.min(10, parseInt($("topk").value, 10) || 5));
  const threshold = Math.max(0, Math.min(6, parseInt($("threshold").value, 10) || 3));
  const damerau = $("damerau").checked;

  const tFull = timeIt(() => fullDpRank(query, WORDS, topK, damerau));
  const tLen = timeIt(() => lengthFilterRank(query, WORDS, topK, threshold, damerau));
  const tBand = timeIt(() => bandedDpRank(query, WORDS, topK, threshold));

  renderList($("res-full"), fullDpRank(query, WORDS, topK, damerau));
  renderList($("res-len"), lengthFilterRank(query, WORDS, topK, threshold, damerau));
  renderList($("res-band"), bandedDpRank(query, WORDS, topK, threshold));

  $("time-full").textContent = `measured ${tFull.toFixed(2)} ms (median of 3)`;
  $("time-len").textContent = `measured ${tLen.toFixed(2)} ms (median of 3)`;
  $("time-band").textContent = `measured ${tBand.toFixed(2)} ms (median of 3)`;
}

["query", "topk", "threshold", "damerau"].forEach(id =>
  $(id).addEventListener("input", runDemo));

/* ---------- benchmark data (from results/results.csv) ---------- */

const BENCH = [
  { size: 200,  full: 1.822,  len: 1.464, band: 0.967, memFull: 3141,    memLen: 2826,  memBand: 301 },
  { size: 500,  full: 4.36,   len: 3.592, band: 2.463, memFull: 5596,    memLen: 5306,  memBand: 323 },
  { size: 1000, full: 9.323,  len: 7.25,  band: 4.721, memFull: 12820,   memLen: 11498, memBand: 323 },
  { size: 2000, full: 17.475, len: 13.789,band: 9.178, memFull: 24117,   memLen: 23522, memBand: 501 },
  { size: 4000, full: 31.244, len: 24.204,band: 16.73, memFull: 176916,  memLen: 155370,memBand: 693 },
];

const SERIES = [
  { key: "full",  label: "Full DP",         color: "var(--accent)",  hex: "#6ee7b7" },
  { key: "len",   label: "Length filter",   color: "var(--accent2)", hex: "#7aa2ff" },
  { key: "band",  label: "Banded DP",       color: "var(--warn)",    hex: "#fbbf24" },
];

function groupedBarChart(containerId, getValue, yFmt, yMax) {
  const W = 520, H = 260, padL = 46, padB = 34, padT = 14, padR = 10;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const groupW = plotW / BENCH.length;
  const barW = groupW / SERIES.length * 0.62;
  const maxV = yMax || Math.max(...BENCH.flatMap(b => SERIES.map(s => getValue(s.key, b))));
  const niceMax = maxV * 1.15;

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  // y gridlines
  for (let i = 0; i <= 4; i++) {
    const y = padT + plotH - (plotH * i / 4);
    const val = niceMax * i / 4;
    svg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#2a3042" stroke-width="1"/>` +
           `<text x="${padL - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="#9aa3b8">${yFmt(val)}</text>`;
  }
  // x labels + bars
  BENCH.forEach((b, gi) => {
    const cx = padL + groupW * gi + groupW / 2;
    svg += `<text x="${cx}" y="${H - 10}" text-anchor="middle" font-size="11" fill="#9aa3b8">${b.size.toLocaleString()}</text>`;
    SERIES.forEach((s, si) => {
      const v = getValue(s.key, b);
      const h = plotH * (v / niceMax);
      const x = cx - (SERIES.length * barW) / 2 + si * barW;
      const y = padT + plotH - h;
      svg += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${(barW - 3).toFixed(1)}" height="${h.toFixed(1)}" rx="3" fill="${s.hex}">` +
             `<title>${s.label} · N=${b.size}: ${v}</title></rect>`;
    });
  });
  svg += `</svg>`;
  containerId.innerHTML = `<div class="chart">${svg}</div>`;

  // legend
  const legend = document.createElement("div");
  legend.className = "legend";
  SERIES.forEach((s, i) => {
    const sp = document.createElement("span");
    sp.className = "l" + (i + 1);
    sp.textContent = s.label;
    legend.appendChild(sp);
  });
  containerId.appendChild(legend);
}

function renderBenchmark() {
  groupedBarChart($("chart-runtime"),
    (key, b) => b[key],
    v => v >= 10 ? v.toFixed(0) : v.toFixed(1));

  // memory in KB
  groupedBarChart($("chart-memory"),
    (key, b) => b["mem" + key[0].toUpperCase() + key.slice(1)] / 1024,
    v => v >= 100 ? v.toFixed(0) : v.toFixed(1));

  const tbody = $("bench-table");
  BENCH.forEach(b => {
    const speedup = (b.full / b.band).toFixed(2);
    const tr = document.createElement("tr");
    tr.innerHTML =
      `<td>${b.size.toLocaleString()}</td>` +
      `<td>${b.full.toFixed(2)} ms</td>` +
      `<td>${b.len.toFixed(2)} ms</td>` +
      `<td>${b.band.toFixed(2)} ms</td>` +
      `<td class="up">${speedup}×</td>`;
    tbody.appendChild(tr);
  });
}

/* ---------- accuracy table ---------- */

const ACC = [
  // category, n, full1, len1, band1, full3, len3, band3
  // Values computed from results/accuracy_details.csv (k = 3).
  ["Substitution",        10, 100, 100, 100, 100, 100, 100],
  ["Insertion",           10, 100, 100, 100, 100, 100, 100],
  ["Deletion",            10,  90,  90,  90, 100, 100, 100],
  ["Transposition",       10,  70,  70,  70, 100, 100, 100],
  ["Two-edit",            10,  20,  20,  20,  40,  40,  40 ],
  ["Three-edit",           8,  50,  62.5, 25,  75,  75,  37.5],
  ["Hard / crowded",       8,  25,  25,  25,  50,  50,  50 ],
  ["No candidate",         6,   0,   0,   0,   0,   0,   0 ],
];

/* init */
runDemo();
renderBenchmark();

// accuracy table — straightforward rendering
(function () {
  const tbody = document.getElementById("acc-table");
  tbody.innerHTML = "";
  ACC.forEach(([cat, n, f1, l1, b1, f3, l3, b3]) => {
    const tr = document.createElement("tr");
    const pct = v => `${v}%`;
    tr.innerHTML =
      `<td>${cat}</td><td>${n}</td>` +
      `<td>${pct(f1)}</td><td>${pct(l1)}</td><td>${pct(b1)}</td>` +
      `<td>${pct(f3)}</td><td>${pct(l3)}</td><td>${pct(b3)}</td>`;
    tbody.appendChild(tr);
  });
})();
