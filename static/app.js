const T = {
  en: {
    title: "Deutschlandticket journey planner", from: "From", to: "To", swap: "Swap start and destination", date: "Date", after: "Leave after",
    within: "Leave within", search: "Search", prefs: "What matters to you", hour: "One hour less travel is worth", ticket: "ICE/IC ticket",
    t_saver: "Saver, booked 1–3 days ahead", t_early: "Cheapest saver ever seen", t_flex: "Flexible", none: "None", maxchanges: "Changes at most", any: "Any",
    maxprice: "Pay at most", metrics: "Product metrics", close: "Close", lang: "Deutsch",
    notes: "Timetable: gtfs.de. Delays: Deutsche Bahn data, October and November 2026. Prices are estimates from published fares, not live offers: check bahn.de before you book, and enter the real price here. Night trains and Flixtrain are not included. Independent student project, not affiliated with Deutsche Bahn.",
    best: "Recommended", fastest: "Fastest", ticket_only: "No extra ticket", safest: "Most reliable",
    free: "€0 extra", about: "about", ch: n => n === 0 ? "direct" : n === 1 ? "1 change" : n + " changes", works: p => `${p}% chance every change works`, direct: "No change to miss",
    legendReg: "Deutschlandticket", legendPaid: "extra ticket", legendRisk: "risky change (over 15% missed)",
    aFree: t => `Take the ${t}. Your Deutschlandticket covers it all.`, aPaid: (t, p, s) => `Take the ${t}. About €${p} extra saves you ${s}.`, aPlain: (t, p) => `Take the ${t} for about €${p} extra.`,
    cmp: (a, b) => `${a} instead of ${b} with regional trains only.`, line: "line", delay: m => `On average, missed connections add ${m} minutes.`,
    lostIntro: (a, p) => `Watch the change at ${a}: in ${p}% of cases you miss the ICE/IC, and a saver ticket is then no longer valid, because it is a separate contract from your Deutschlandticket.`,
    riskIntro: (a, p, d) => `The change at ${a} is tight: it is missed in ${p}% of cases, and you would then arrive ${d} later.`,
    change: (n, w) => `${n} min to change` + (w ? `, including a ${w} min walk` : ""), miss: p => `missed in ${p}% of cases`,
    then: (a, d, e) => d === 0 && !e ? "You would still arrive on time." : `You would arrive at ${a}` + (d ? ` (+${dur(d)})` : "") + (e ? ` and need a new ticket for about €${Math.round(e)}.` : "."),
    lost: "Your saver ticket would be lost.", nolost: "Your ticket stays valid.", noway: "No later connection found.",
    real: "Real price on bahn.de", apply: "Use price", choose: "Choose this route", chosen: "Chosen",
    none_found: "No route fits these limits. Allow more changes, a higher price or a longer departure window.", e_date: (a, b) => `The timetable covers ${a} to ${b}. Pick a date in that range.`, e_same: "Start and destination are the same station.", e_invalid: "Pick both stations from the list.", e_net: "The planner did not answer. Check that app.py is still running, then search again.",
    m: { searches: "Searches", search_to_selection: "Searches that end in a choice", recommendation_acceptance: "Choices that follow the recommendation", avg_minutes_saved_vs_regional_only: "Average minutes saved vs regional only", avg_euros_saved_vs_fastest: "Average euros saved vs fastest route" }, mNote: "Counted only on this computer, from your own test searches. Not real users.",
  },
  de: {
    title: "Reiseplaner fürs Deutschlandticket", from: "Von", to: "Nach", swap: "Start und Ziel tauschen", date: "Datum", after: "Abfahrt ab",
    within: "Abfahrt innerhalb", search: "Suchen", prefs: "Was dir wichtig ist", hour: "Eine Stunde weniger Fahrt ist mir wert:", ticket: "ICE/IC-Ticket",
    t_saver: "Sparpreis, 1–3 Tage vorher", t_early: "Günstigster je gesehener Sparpreis", t_flex: "Flexpreis", none: "Keine", maxchanges: "Höchstens umsteigen", any: "Egal",
    maxprice: "Höchstens zahlen", metrics: "Produktkennzahlen", close: "Schließen", lang: "English",
    notes: "Fahrplan: gtfs.de. Verspätungen: Daten der Deutschen Bahn, Oktober und November 2026. Preise sind Schätzungen aus veröffentlichten Fahrpreisen, keine Live-Angebote: Prüfe vor dem Kauf bahn.de und trag den echten Preis hier ein. Nachtzüge und Flixtrain fehlen. Unabhängiges Studienprojekt, keine Verbindung zur Deutschen Bahn.",
    best: "Empfohlen", fastest: "Am schnellsten", ticket_only: "Ohne Zusatzticket", safest: "Am zuverlässigsten",
    free: "0 € extra", about: "ca.", ch: n => n === 0 ? "direkt" : n + "× umsteigen", works: p => `Zu ${p}% klappen alle Umstiege`, direct: "Kein Umstieg nötig",
    legendReg: "Deutschlandticket", legendPaid: "Zusatzticket", legendRisk: "riskanter Umstieg (über 15% verpasst)",
    aFree: t => `Nimm die Verbindung um ${t}. Dein Deutschlandticket gilt überall.`, aPaid: (t, p, s) => `Nimm die Verbindung um ${t}. Für etwa ${p} € extra sparst du ${s}.`, aPlain: (t, p) => `Nimm die Verbindung um ${t} für etwa ${p} € extra.`,
    cmp: (a, b) => `${a} statt ${b} nur mit Regionalzügen.`, line: "Linie", delay: m => `Verpasste Anschlüsse kosten im Schnitt ${m} Minuten.`,
    lostIntro: (a, p) => `Achte auf den Umstieg in ${a}: In ${p}% der Fälle verpasst du den ICE/IC, und ein Sparpreis gilt dann nicht mehr, weil er ein eigener Vertrag neben dem Deutschlandticket ist.`,
    riskIntro: (a, p, d) => `Der Umstieg in ${a} ist knapp: Er wird in ${p}% der Fälle verpasst, dann kommst du ${d} später an.`,
    change: (n, w) => `${n} Min. zum Umsteigen` + (w ? `, davon ${w} Min. Fußweg` : ""), miss: p => `in ${p}% der Fälle verpasst`,
    then: (a, d, e) => d === 0 && !e ? "Du kämst trotzdem pünktlich an." : `Du kämst um ${a} an` + (d ? ` (+${dur(d)})` : "") + (e ? ` und bräuchtest ein neues Ticket für etwa ${Math.round(e)} €.` : "."),
    lost: "Dein Sparpreis wäre verloren.", nolost: "Dein Ticket bleibt gültig.", noway: "Keine spätere Verbindung gefunden.",
    real: "Echter Preis auf bahn.de", apply: "Preis nutzen", choose: "Diese Route wählen", chosen: "Gewählt",
    none_found: "Keine Route passt zu diesen Grenzen. Erlaube mehr Umstiege, einen höheren Preis oder ein längeres Abfahrtsfenster.", e_date: (a, b) => `Der Fahrplan gilt vom ${a} bis ${b}. Wähle ein Datum in diesem Zeitraum.`, e_same: "Start und Ziel sind derselbe Bahnhof.", e_invalid: "Wähle beide Bahnhöfe aus der Liste.", e_net: "Der Planer antwortet nicht. Prüfe, ob app.py noch läuft, und such noch einmal.",
    m: { searches: "Suchen", search_to_selection: "Suchen, die mit einer Wahl enden", recommendation_acceptance: "Wahl folgt der Empfehlung", avg_minutes_saved_vs_regional_only: "Ø gesparte Minuten gegenüber nur Regionalzügen", avg_euros_saved_vs_fastest: "Ø gesparte Euro gegenüber der schnellsten Route" }, mNote: "Nur auf diesem Rechner gezählt, aus deinen eigenen Testsuchen. Keine echten Nutzer.",
  },
};
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const clock = m => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const dur = m => { m = Math.round(m); const h = Math.floor(m / 60), r = m % 60; return h ? `${h} h${r ? ` ${r} min` : ""}` : `${r} min`; };
const pct = x => Math.round(x * 100), iso = d => `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6)}`;
let lang = localStorage.lang === "de" ? "de" : "en", t = T[lang], setup, data = null, open = null, chosen = null, prices = {}, seq = 0, error = null;
const pick = { origin: null, target: null };

function words() {
  t = T[lang]; document.documentElement.lang = lang; document.title = t.title;
  document.querySelectorAll("[data-t]").forEach(e => e.textContent = t[e.dataset.t]);
  document.querySelectorAll("[data-ta]").forEach(e => { e.ariaLabel = e.title = t[e.dataset.ta]; });
  $("lang").textContent = t.lang; $("hourOut").textContent = lang === "de" ? $("hour").value + " €" : "€" + $("hour").value;
  $("legend").innerHTML = `<span class="key" style="--c:var(--reg)">${t.legendReg}</span><span class="key" style="--c:var(--paid)">${t.legendPaid}</span><span class="key" style="--c:var(--bad)">${t.legendRisk}</span>`;
}

function combo(id) {
  const input = $(id), list = $(id + "List"); let items = [], at = 0, timer;
  const hide = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); };
  const take = s => { pick[id] = s; input.value = s.name; hide(); };
  const draw = () => { list.innerHTML = items.map((s, i) => `<li role="option" aria-selected="${i === at}" data-i="${i}">${esc(s.name)}</li>`).join(""); list.hidden = !items.length; input.setAttribute("aria-expanded", String(!!items.length)); };
  input.oninput = () => { pick[id] = null; clearTimeout(timer); timer = setTimeout(async () => { const q = input.value; const r = await (await fetch("/api/stations?q=" + encodeURIComponent(q))).json(); if (q === input.value) { items = r; at = 0; draw(); } }, 120); };
  input.onkeydown = e => {
    if (list.hidden) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { at = (at + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length; draw(); e.preventDefault(); }
    else if (e.key === "Enter") { take(items[at]); e.preventDefault(); } else if (e.key === "Escape") hide();
  };
  list.onmousedown = e => { const li = e.target.closest("li"); if (li) { take(items[li.dataset.i]); e.preventDefault(); } };
  input.onfocus = () => input.select();
  input.onblur = () => { if (!pick[id] && items.length && input.value.length > 1) take(items[0]); hide(); };
}

async function search(fresh) {
  if (!pick.origin || !pick.target) { data = null; error = t.e_invalid; return render(); }
  if (fresh) { prices = {}; chosen = null; }
  const mine = ++seq, [h, m] = $("time").value.split(":").map(Number);
  const body = { origin: pick.origin.id, target: pick.target.id, date: $("date").value, start: h * 60 + m, window: +$("window").value, hour_value: +$("hour").value,
    ticket: $("ticket").value, card: $("card").value, max_changes: +$("changes").value, max_price: $("maxprice").value, prices, search_id: fresh ? null : data?.search_id };
  $("results").classList.add("busy"); $("answer").classList.add("busy");
  try {
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }), out = await res.json();
    if (mine !== seq) return;
    if (!res.ok) { data = null; error = out.error === "date" ? t.e_date(iso(setup.first), iso(setup.last)) : out.error === "same" ? t.e_same : t.e_invalid; }
    else { data = out; error = null; if (fresh || !out.options.some(o => o.key === open)) open = out.options.find(o => o.tags.includes("best"))?.key; }
  } catch { if (mine === seq) { data = null; error = t.e_net; } }
  $("results").classList.remove("busy"); $("answer").classList.remove("busy"); render();
}

// Timetable names long-distance trains by line ("ICE 29"), which looks like a train number
const short = l => l.paid ? l.line.split(" ")[0] : l.line, full = l => { const [k, n] = l.line.split(" "); return l.paid && n ? `<b>${esc(k)}</b> (${t.line} ${esc(n)})` : `<b>${esc(l.line)}</b>`; };
const euro = o => { const n = Math.round(o.price); return o.price === 0 ? t.free : (o.own_price ? "" : t.about + " ") + (lang === "de" ? `${n} €` : `€${n}`); };
function render() {
  const A = $("answer"), R = $("results");
  if (error || !data) { A.innerHTML = error ? `<p>${esc(error)}</p>` : ""; R.innerHTML = ""; return map(null); }
  if (!data.options.length) { A.innerHTML = `<p>${t.none_found}</p>`; R.innerHTML = ""; return map(null); }
  const best = data.options.find(o => o.tags.includes("best")), p = Math.round(best.price);
  const title = !best.price ? t.aFree(clock(best.dep)) : best.saved > 0 ? t.aPaid(clock(best.dep), p, dur(best.saved)) : t.aPlain(clock(best.dep), p);
  const lost = best.changes.find(c => c.lost && c.miss >= .03);
  const tight = best.changes.find(c => c !== lost && c.miss >= .2 && c.delay > 0);
  A.innerHTML = `<h2>${title}</h2><p>${best.price && best.saved > 0 ? t.cmp(dur(best.duration), dur(best.duration + best.saved)) + " " : ""}${best.expected_delay >= 5 ? t.delay(best.expected_delay) : ""}</p>${lost ? `<p>${esc(t.lostIntro(lost.at, pct(lost.miss)))}</p>` : ""}${tight ? `<p>${esc(t.riskIntro(tight.at, pct(tight.miss), dur(tight.delay)))}</p>` : ""}`;
  const lo = Math.floor(Math.min(...data.options.map(o => o.dep)) / 60) * 60, hi = Math.ceil(Math.max(...data.options.map(o => o.arr)) / 60) * 60, span = hi - lo, x = m => (m - lo) / span * 100;
  const step = span > 900 ? 180 : span > 420 ? 120 : 60;
  let axis = ""; for (let m = lo; m <= hi; m += step) axis += `<span style="left:${x(m)}%">${clock(m)}</span>`;
  R.innerHTML = `<div class="axis" aria-hidden="true">${axis}</div>` + data.options.map(o => {
    const on = o.key === open, tags = o.tags.map(k => `<span class="tag">${t[k]}</span>`).join("");
    const bar = o.legs.map(l => `<span class="seg${l.paid ? " paid" : ""}" style="left:${x(l.dep)}%;width:${(l.arr - l.dep) / span * 100}%">${(l.arr - l.dep) / span > .06 ? esc(short(l)) : ""}</span>`).join("")
      + o.changes.map((c, i) => c.miss > .15 ? `<span class="risk" style="left:${x((o.legs[i].arr + o.legs[i + 1].dep) / 2)}%"></span>` : "").join("");
    return `<article class="opt${on ? " on" : ""}"><button class="head" aria-expanded="${on}" data-open="${esc(o.key)}"><span class="nums">${tags}<span class="t">${clock(o.dep)} – ${clock(o.arr)}</span><span class="m">${dur(o.duration)}</span><span class="m">${t.ch(o.legs.length - 1)}</span><span class="m">${o.changes.length ? t.works(pct(o.works)) : t.direct}</span><span class="p">${euro(o)}</span></span><span class="bar" style="display:block;--h:${step / span * 100}%;--o:0">${bar}</span></button>${on ? more(o) : ""}</article>`;
  }).join("");
  map(data.options.find(o => o.key === open));
}

function more(o) {
  let rows = "";
  o.legs.forEach((l, i) => {
    rows += `<li class="leg"><span>${clock(l.dep)} – ${clock(l.arr)}</span><span>${full(l)} ${esc(l.frm)} → ${esc(l.to)}</span></li>`;
    const c = o.changes[i]; if (!c) return;
    const then = c.arr === null ? t.noway : t.then(clock(c.arr), c.delay, c.extra);
    rows += `<li class="chg${c.miss > .15 ? " hot" : ""}"><strong>${esc(c.at)}</strong>: ${t.change(c.minutes, c.walk)}, ${t.miss(pct(c.miss))}. ${then} ${c.lost ? `<span class="warn">${t.lost}</span>` : o.price && $("ticket").value !== "flex" ? t.nolost : ""}</li>`;
  });
  const price = o.price || o.own_price ? `<label><span>${t.real}</span><input type="number" min="0" step="0.01" inputmode="decimal" placeholder="€" value="${o.own_price ? o.price : ""}" data-price="${esc(o.key)}"></label>` : "";
  return `<div class="more"><ol>${rows}</ol><div class="act"><button data-choose="${esc(o.key)}" ${chosen === o.key ? "disabled" : ""}>${chosen === o.key ? t.chosen : t.choose}</button>${price}</div></div>`;
}

const px = ([la, lo]) => [((lo - 5.8) / 9.3 * 390 + 5).toFixed(1), ((55.1 - la) / 7.9 * 530 + 5).toFixed(1)];
let dots = "";
function map(o) {
  if (!dots && setup) dots = `<path fill="none" stroke="#b9c4ce" stroke-width="2" stroke-linecap="round" d="${setup.dots.map(d => { const [x, y] = px(d); return `M${x} ${y}h0`; }).join("")}"/>`;
  let s = dots;
  if (o) {
    for (const l of o.legs) s += `<polyline fill="none" stroke="var(--${l.paid ? "paid" : "reg"})" stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round" points="${l.path.map(p => px(p).join()).join(" ")}"/>`;
    const ends = [[o.legs[0].path[0], o.legs[0].frm], ...o.legs.map(l => [l.path.at(-1), l.to])];
    // Try beside, above and below each stop, and take the first spot that covers nothing
    const pts = ends.map(([p]) => px(p).map(Number)), taken = [];
    ends.forEach(([, n], i) => {
      const [x, y] = pts[i], w = n.length * 8.2, spots = [[x + 10, y + 5], [x - 10 - w, y + 5], [x - w / 2, y - 12], [x - w / 2, y + 22], [x - w + 8, y - 12], [x - w + 8, y + 22], [x + 6, y + 22]];
      const clear = ([l, b]) => l > 0 && l + w < 400 && !pts.some(([a, c]) => a > l - 6 && a < l + w + 6 && c > b - 18 && c < b + 8) && !taken.some(q => l < q.l + q.w && q.l < l + w && Math.abs(q.b - b) < 16);
      const [l, b] = spots.find(clear) || spots[0]; taken.push({ l, b, w });
      s += `<circle cx="${x}" cy="${y}" r="5" fill="#fff" stroke="var(--ink)" stroke-width="2.5"/><text x="${l}" y="${b}" textLength="${w}" lengthAdjust="spacing" font-size="15" font-weight="600" fill="var(--ink)" stroke="var(--bg)" stroke-width="4" paint-order="stroke">${esc(n)}</text>`;
    });
    $("map").setAttribute("aria-label", ends.map(e => e[1]).join(" → "));
  }
  $("map").innerHTML = s;
}

$("results").onclick = async e => {
  const c = e.target.closest("[data-choose]"), b = e.target.closest("[data-open]");
  if (c) {
    const o = data.options.find(o => o.key === c.dataset.choose), fast = data.options.find(o => o.tags.includes("fastest"));
    chosen = o.key; render();
    await fetch("/api/choose", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ search_id: data.search_id, is_best: o.tags.includes("best"), minutes_saved: o.saved, euros_saved: fast ? fast.price - o.price : null }) });
  } else if (b) { open = open === b.dataset.open ? null : b.dataset.open; render(); [...document.querySelectorAll("[data-open]")].find(x => x.dataset.open === b.dataset.open)?.focus(); }
};
$("results").onchange = e => { const k = e.target.dataset.price; if (!k) return; if (e.target.value === "") delete prices[k]; else prices[k] = +e.target.value; search(false); };
$("form").onsubmit = e => { e.preventDefault(); search(true); };
let wait; const again = () => { clearTimeout(wait); wait = setTimeout(() => data && search(false), 150); };
$("hour").oninput = () => { words(); again(); };
["ticket", "card", "changes", "maxprice"].forEach(i => $(i).onchange = () => { if (i === "ticket" || i === "card") prices = {}; again(); });
$("swap").onclick = () => { [pick.origin, pick.target] = [pick.target, pick.origin]; [$("origin").value, $("target").value] = [$("target").value, $("origin").value]; };
$("lang").onclick = () => { lang = localStorage.lang = lang === "en" ? "de" : "en"; words(); render(); };
$("metricsBtn").onclick = async () => {
  const m = await (await fetch("/api/metrics")).json(), show = (k, v) => v == null ? "–" : /selection|acceptance/.test(k) ? pct(v) + "%" : v;
  $("metricsBody").innerHTML = `<p>${t.mNote}</p><dl>${Object.entries(t.m).map(([k, n]) => `<dt>${n}</dt><dd>${show(k, m[k])}</dd>`).join("")}</dl>`; $("metrics").showModal();
};
(async () => {
  words(); combo("origin"); combo("target");
  setup = await (await fetch("/api/setup")).json();
  for (const k of ["origin", "target"]) { pick[k] = setup[k]; $(k).value = setup[k].name; }
  $("date").min = iso(setup.first); $("date").max = iso(setup.last); $("date").value = iso(setup.date);
  search(true);
})();
