"use strict";
/* Same rules as the measures in powerbi/: an alert is a report with more than 10% of the portfolio
   unpaid for over 90 days, and shares are over the reports with a usable figure. */
const TEXT = {
  pt: {
    loc: "pt-BR", doc: "Painel de alertas de CRI e CRA", story: "Reportagem", tabs: ["Alertas do mês", "Por securitizadora"],
    type: "Tipo", all: "Todos", both: "CRI e CRA", month: "Mês", prev: "Mês anterior", next: "Próximo mês",
    noteAlerts: (m, n, t) => `${m}: ${n} relatórios de ${t}. Em alerta: mais de 10% da carteira vencida e não paga há mais de 90 dias.`,
    noteIssuers: (m, u, n, t, bad, late) => `${m}: ${u} de ${n} relatórios de ${t} têm dados utilizáveis.` + (bad ? ` Dos outros ${bad}, ${late} mostram sinal de atraso em outro campo.` : ""),
    kpi: { on: "Em alerta", entered: "Entraram", back: "Voltaram ou já começaram em alerta", under: "Abaixo do limite", still: "Ainda sem pagamento", none: "Sem relatório utilizável", amount: "Vencidos há mais de 90 dias", reporting: "Securitizadoras com relatório", with: "Com alertas", usable: "Relatórios utilizáveis", issues: "Emissões em alerta", share: "Parcela em alerta", top: "Dos alertas, nas cinco maiores" },
    vs: (d, m) => d ? `${d} desde ${m}` : `Igual a ${m}`, points: "p.p.", bn: "bi", hCount: "Emissões em alerta por mês", pCount: "Meses completos desde julho de 2022, quando os relatórios de CRI passaram a ter este dado. Clique em um mês para vê-lo.",
    hIn: "Entraram na lista", pIn: "Valor vencido há mais de 90 dias, em R$ milhões, e parcela da carteira", hOut: "Saíram da lista", pOut: "Último relatório em alerta, em R$ milhões. Sair nem sempre é recuperação.",
    hIssuers: "Securitizadoras", pIssuers: "Escolha uma para ver o histórico. Valor em R$ milhões, vencido há mais de 90 dias.", hShare: "Parcela das emissões em alerta por mês", pShare: "Sobre os relatórios utilizáveis. Meses completos desde julho de 2022.",
    hIssues: "Emissões em alerta", pIssues: "Valor em R$ milhões. Desde ≤: já estava acima do limite no primeiro relatório.", clear: n => `Mostrar todas (agora: ${n})`, everyone: "Todas as securitizadoras",
    col: { code: "Código", issuer: "Securitizadora", move: "Movimento", amount: "Valor", share: "Parcela", reports: "Relatórios", bad: "Não utilizáveis", late: "Sinal de atraso", on: "Em alerta", before: "Um ano antes", since: "Desde" },
    move: ["Entrou", "Continua", "Voltou", "Já começou em alerta", "Abaixo do limite", "Ainda sem pagamento", "Sem relatório utilizável"],
    empty: "Nenhuma emissão neste mês.", loading: "Carregando os dados…", failed: "Não foi possível carregar os dados. Recarregue a página em alguns minutos.",
    thousands: "Os valores em reais de CRA deste mês estão subestimados. Até novembro de 2023, os relatórios da Eco parecem informar os valores em milhares de reais. As contagens e as parcelas não são afetadas.",
    mirrored: "Entre setembro de 2025 e março de 2026, os alertas de CRA da Canal podem ser erro de preenchimento: em setembro de 2025, o valor vencido é idêntico ao valor a vencer em 21 emissões.",
    foot: d => ["Fonte: dados abertos da CVM (ODbL), como informados pelas securitizadoras." + (d ? ` Arquivos verificados em ${d}.` : "") + " Alerta não é calote, nota de crédito nem recomendação de investimento.", "As emissões aparecem só pelo código, porque muitos nomes citam o devedor. A securitizadora administra a emissão e envia o relatório; a dívida não é dela."]
  },
  en: {
    loc: "en-US", doc: "CRI and CRA alerts dashboard", story: "Data story", tabs: ["Alerts of the month", "By issuer"],
    type: "Type", all: "All", both: "CRI and CRA", month: "Month", prev: "Previous month", next: "Next month",
    noteAlerts: (m, n, t) => `${m}: ${n} ${t} reports. On alert: more than 10% of the portfolio unpaid for over 90 days.`,
    noteIssuers: (m, u, n, t, bad, late) => `${m}: ${u} of ${n} ${t} reports have a usable figure.` + (bad ? ` Of the other ${bad}, ${late} show signs of late payment.` : ""),
    kpi: { on: "On alert", entered: "Entered", back: "Returned or first seen", under: "Back under the limit", still: "Still unpaid", none: "No usable report", amount: "Unpaid over 90 days", reporting: "Issuers reporting", with: "Issuers with alerts", usable: "Reports with a usable figure", issues: "Issues on alert", share: "Share on alert", top: "Alerts in the top five issuers" },
    vs: (d, m) => d ? `${d} since ${m}` : `Same as ${m}`, points: "pp", bn: "bn", hCount: "Issues on alert by month", pCount: "Complete months since July 2022, when CRI reports started to carry this figure. Click a month to see it.",
    hIn: "Joined the alert list", pIn: "Amount unpaid for over 90 days, in R$ million, and its share of the portfolio", hOut: "Left the alert list", pOut: "Last report on alert, in R$ million. Leaving is not always a recovery.",
    hIssuers: "Issuers", pIssuers: "Select one for its history. Amount in R$ million, over 90 days late.", hShare: "Share of issues on alert by month", pShare: "Over reports with a usable figure. Complete months since July 2022.",
    hIssues: "Issues on alert", pIssues: "Amount in R$ million. Since ≤: over the limit from the first report.", clear: n => `Show all (now: ${n})`, everyone: "All issuers",
    col: { code: "Code", issuer: "Issuer", move: "Movement", amount: "Amount", share: "Share", reports: "Reports", bad: "Unusable", late: "Late sign", on: "On alert", before: "Year before", since: "Since" },
    move: ["Entered", "Stayed", "Returned", "First seen", "Back under limit", "Still unpaid", "No usable report"],
    empty: "No issues this month.", loading: "Loading the data…", failed: "The data could not be loaded. Reload the page in a few minutes.",
    thousands: "CRA amounts in reais for this month are understated. Until November 2023, Eco's reports appear to give amounts in thousands of reais. Counts and shares are not affected.",
    mirrored: "Between September 2025 and March 2026, Canal's CRA alerts may be a filing error: in September 2025, the overdue amount is identical to the amount not yet due in 21 issues.",
    foot: d => ["Source: CVM open data (ODbL), as reported by the issuers." + (d ? ` Files checked on ${d}.` : "") + " An alert is not a default, a rating or investment advice.", "Issues are shown only by code because many names mention the debtor. The issuer runs the issue and files the report; the debt is not its own."]
  }
};
const FROM = "2022-07", ON = 4; // the first ON movements are the issues on alert
const COLORS = { CRA: "var(--cra)", CRI: "var(--cri)" }, NS = "http://www.w3.org/2000/svg";
const $ = id => document.getElementById(id);
const state = { lang: "pt", tab: "alerts", type: "", month: "", issuer: null, sort: {} };
let D, L = TEXT.pt;

const h = (tag, attrs = {}, ...kids) => { const e = document.createElement(tag); for (const k in attrs) k === "style" ? e.style.cssText = attrs[k] : e.setAttribute(k, attrs[k]); e.append(...kids); return e; };
const s = (tag, attrs = {}, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
const num = (v, d = 0) => v.toLocaleString(L.loc, { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (v, d = 1) => v == null ? "" : num(100 * v, d) + "%";
const day = (iso, options) => new Date(iso + "T12:00:00Z").toLocaleDateString(L.loc, { timeZone: "UTC", ...options });
const monthName = (m, long) => { const t = day(m + "-15", { month: long ? "long" : "short", year: "numeric" }); return long ? t : t.replace(". de ", " "); };
const sum = (rows, f) => rows.reduce((a, r) => a + f(r), 0);
const ratio = (a, b) => b ? a / b : null;

/* ---------- figures ---------- */
const reportsOf = m => (D.byMonth[m]?.reports || []).filter(r => !state.type || r.type === state.type);
const alertsOf = m => (D.byMonth[m]?.alerts || []).filter(r => !state.type || r.type === state.type);
const onAlert = rows => rows.filter(r => r.move < ON);
function shift(m, months) { const [y, k] = m.split("-").map(Number), t = y * 12 + k - 1 + months; return `${Math.floor(t / 12)}-${String(t % 12 + 1).padStart(2, "0")}`; }
function shareOf(m, issuer = null) {
  const mine = r => issuer == null || r.issuer === issuer;
  return ratio(onAlert(alertsOf(m)).filter(mine).length, sum(reportsOf(m).filter(mine), r => r.usable));
}
function issuerRows(m) {
  const past = shift(m, -12), rows = new Map();
  for (const r of reportsOf(m)) {
    const x = rows.get(r.issuer) || { issuer: r.issuer, name: D.names[r.issuer], reports: 0, usable: 0, late: 0, on: 0, amount: null };
    x.reports += r.reports; x.usable += r.usable; x.late += r.late; rows.set(r.issuer, x);
  }
  for (const a of onAlert(alertsOf(m))) { const x = rows.get(a.issuer); x.on++; x.amount += a.amount; }
  for (const x of rows.values()) { x.bad = x.reports - x.usable; x.share = ratio(x.on, x.usable); x.before = past >= FROM ? shareOf(past, x.issuer) : null; }
  return [...rows.values()];
}

/* ---------- pieces ---------- */
/* Names typed all in capitals are hard to read: "BSI CAPITAL SECURITIZADORA" -> "BSI Capital Securitizadora". */
function readable(name) {
  if (name !== name.toUpperCase()) return name;
  return name.split(" ").map(w => /^(DE|DO|DA|DOS|DAS|E)$/.test(w) ? w.toLowerCase() : w.length <= 3 && w !== "CIA" || /[./]/.test(w) ? w : w[0] + w.slice(1).toLowerCase()).join(" ");
}
function tiles(id, items) { $(id).replaceChildren(...items.map(([value, label, extra]) => h("li", {}, h("b", {}, value), h("span", {}, label), ...(extra ? [h("small", {}, extra)] : [])))); }
function change(now, before, format) {
  if (before == null || now == null) return "";
  const size = format(Math.abs(now - before)), same = size === format(0);
  return L.vs(same ? "" : (now > before ? "+" : "−") + size, monthName(shift(state.month, -1)));
}
function table(id, columns, rows, initial, pick) {
  const box = $(id), order = [state.sort[id], initial].find(o => columns.some(c => c.key === o?.key)), column = columns.find(c => c.key === order.key), keep = box.scrollTop;
  if (!rows.length) { box.replaceChildren(h("p", { class: "empty" }, L.empty)); return; }
  const value = column.sort || (r => r[column.key]);
  const sorted = rows.toSorted((a, b) => { const x = value(a), y = value(b); if (x == null || y == null) return (x == null) - (y == null); return (typeof x === "string" ? x.localeCompare(y, L.loc) : x - y) * (order.down ? -1 : 1); });
  const head = h("tr", {}, ...columns.map(c => {
    const b = h("button", { type: "button" }, c.label);
    b.addEventListener("click", () => { state.sort[id] = { key: c.key, down: order.key === c.key ? !order.down : !c.text }; draw(); [...$(id).querySelectorAll("thead button")][columns.indexOf(c)]?.focus(); });
    return h("th", { scope: "col", class: c.text ? "t" : "", ...(order.key === c.key ? { "aria-sort": order.down ? "descending" : "ascending" } : {}) }, b);
  }));
  box.replaceChildren(h("table", {}, h("thead", {}, head), h("tbody", {}, ...sorted.map(r => h("tr", pick?.(r) ? { class: "pick" } : {}, ...columns.map(c => h("td", { class: [c.text ? "t" : "", c.cls || ""].join(" ").trim() }, c.show ? c.show(r) : r[c.key])))))));
  box.scrollTop = keep;
}
function chart(id, months, series, format, label, height) {
  const el = $(id), W = Math.max(280, el.clientWidth), H = height, all = series.flatMap(x => x.values).filter(v => v != null);
  const top = Math.max(...all, 1e-9), unit = 10 ** Math.floor(Math.log10(top)), step = [.2, .25, .5, 1, 2, 2.5, 5].map(k => k * unit).find(k => top / k <= 4 && (format !== num || k >= 1)), max = Math.ceil(top / step) * step;
  const ticks = Array.from({ length: Math.round(max / step) + 1 }, (_, i) => i * step), n = months.length, m = { t: 10, r: 14, b: 24, l: 46 };
  const x = i => m.l + (W - m.l - m.r) * i / (n - 1), y = v => H - m.b - (H - m.t - m.b) * v / max;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": label, tabindex: "0" });
  for (const t of ticks) svg.append(s("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), stroke: t ? "var(--grid)" : "var(--axis)" }), s("text", { x: m.l - 8, y: y(t) + 4, "text-anchor": "end" }, format === num ? num(t) : pct(t, Number.isInteger(+(100 * step).toFixed(6)) ? 0 : 1)));
  months.forEach((mo, i) => { if (mo.endsWith("-01")) svg.append(s("text", { x: x(i), y: H - 5, "text-anchor": "middle" }, mo.slice(0, 4))); });
  const chosen = months.indexOf(state.month);
  if (chosen >= 0) svg.append(s("line", { x1: x(chosen), x2: x(chosen), y1: m.t, y2: H - m.b, stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
  for (const line of series) {
    let d = "", pen = false;
    line.values.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; pen = true; });
    svg.append(s("path", { d, fill: "none", stroke: line.color, "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round" }));
    if (chosen >= 0 && line.values[chosen] != null) svg.append(s("circle", { cx: x(chosen), cy: y(line.values[chosen]), r: 5.5, fill: line.color, stroke: "var(--page)", "stroke-width": 2 }));
  }
  const hair = s("line", { y1: m.t, y2: H - m.b, stroke: "var(--ink-2)", visibility: "hidden" }), tip = h("div", { class: "tip" });
  svg.append(hair, s("rect", { x: m.l, y: 0, width: W - m.l - m.r, height: H, fill: "transparent" }));
  let at = chosen >= 0 ? chosen : n - 1;
  const show = i => {
    at = Math.max(0, Math.min(n - 1, i)); hair.setAttribute("x1", x(at)); hair.setAttribute("x2", x(at)); hair.setAttribute("visibility", "visible");
    tip.replaceChildren(h("b", {}, monthName(months[at])), ...series.filter(q => q.values[at] != null).map(q => h("div", {}, h("i", { style: "background:" + q.color }), h("b", {}, format(q.values[at])), " " + q.name)));
    tip.style.opacity = 1; tip.style.left = Math.max(0, x(at) + 12 + tip.offsetWidth > W ? x(at) - tip.offsetWidth - 12 : x(at) + 12) + "px";
  };
  const hide = () => { tip.style.opacity = 0; hair.setAttribute("visibility", "hidden"); };
  const near = e => { const b = svg.getBoundingClientRect(); return Math.round(((e.clientX - b.left) * W / b.width - m.l) / (W - m.l - m.r) * (n - 1)); };
  svg.addEventListener("pointermove", e => show(near(e))); svg.addEventListener("pointerleave", hide); svg.addEventListener("blur", hide);
  svg.addEventListener("focus", () => { if (svg.matches(":focus-visible")) show(at); });
  svg.addEventListener("click", e => go({ month: months[Math.max(0, Math.min(n - 1, near(e)))] }));
  svg.addEventListener("keydown", e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d) { e.preventDefault(); show(at + d); } if (e.key === "Enter") { go({ month: months[at] }); $(id).querySelector("svg").focus(); } });
  el.replaceChildren(svg, tip);
}
const legend = (id, series) => $(id).replaceChildren(...series.map(q => h("li", {}, h("i", { style: "background:" + q.color }), q.name)));

/* ---------- pages ---------- */
const COL = {
  code: () => ({ key: "code", label: L.col.code, text: true, cls: "code" }),
  issuer: () => ({ key: "name", label: L.col.issuer, text: true, cls: "name" }),
  move: () => ({ key: "move", label: L.col.move, text: true, sort: r => L.move[r.move], show: r => L.move[r.move] }),
  amount: () => ({ key: "amount", label: L.col.amount, show: r => r.amount == null ? "" : num(r.amount, 1) }),
  share: d => ({ key: "share", label: L.col.share, show: r => pct(r.share, d) })
};
/* On a phone the code and the other text go under the issuer's name, so that the figures fit. */
const phone = () => innerWidth <= 640;
const slim = (columns, note) => !phone() ? columns : [{ ...COL.issuer(), show: r => { const d = document.createDocumentFragment(); d.append(r.name, h("small", {}, `${r.code} · ${note(r)}`)); return d; } }, ...columns.filter(c => c.key === "amount" || c.key === "share")];
const recent = () => D.months.filter(m => m >= FROM);
const BY_AMOUNT = { key: "amount", down: true };
function drawAlerts() {
  const m = state.month, rows = alertsOf(m), on = onAlert(rows), count = (...k) => num(rows.filter(r => k.includes(r.move)).length), money = v => `R$\u00a0${num(v / 1000, 1)}\u00a0${L.bn}`;
  const last = shift(m, -1), known = D.months.includes(last), before = known ? onAlert(alertsOf(last)) : null, k = L.kpi, total = sum(on, r => r.amount);
  tiles("tiles-alerts", [
    [num(on.length), k.on, change(on.length, before?.length, num)], [count(0), k.entered], [count(2, 3), k.back], [count(4), k.under], [count(5), k.still], [count(6), k.none],
    [money(total), k.amount, change(total, before && sum(before, r => r.amount), money)]
  ]);
  const series = (state.type ? [state.type] : ["CRA", "CRI"]).map(t => ({ name: t, color: COLORS[t], values: recent().map(mo => D.byMonth[mo].alerts.filter(a => a.move < ON && a.type === t).length) }));
  chart("c-count", recent(), series, num, L.hCount, 300); legend("l-count", series);
  const cols = slim([COL.code(), COL.issuer(), COL.move(), COL.amount(), COL.share(0)], r => L.move[r.move]);
  table("t-in", cols, on.filter(r => r.move !== 1), BY_AMOUNT); table("t-out", cols, rows.filter(r => r.move >= ON), BY_AMOUNT);
}
function drawIssuers() {
  const m = state.month, rows = issuerRows(m), on = onAlert(alertsOf(m)), usable = sum(rows, r => r.usable), k = L.kpi, share = shareOf(m), last = shift(m, -1);
  if (state.issuer != null && !D.issuers[state.issuer]) state.issuer = null;
  const five = rows.map(r => r.on).sort((a, b) => b - a).slice(0, 5).reduce((a, b) => a + b, 0);
  tiles("tiles-issuers", [
    [num(rows.length), k.reporting], [num(rows.filter(r => r.on).length), k.with], [num(usable), k.usable], [num(on.length), k.issues],
    [pct(share) || "–", k.share, D.months.includes(last) ? change(share, shareOf(last), v => `${num(100 * v, 1)} ${L.points}`) : ""], [pct(ratio(five, on.length), 0) || "–", k.top]
  ]);
  const choose = r => { const b = h("button", { type: "button", "aria-pressed": String(state.issuer === r.issuer) }, r.name); b.addEventListener("click", () => { const id = state.issuer === r.issuer ? null : r.issuer; go({ issuer: id }); [...$("t-issuers").querySelectorAll("td button")].find(x => x.textContent === r.name)?.focus({ preventScroll: true }); }); return b; };
  table("t-issuers", [
    { ...COL.issuer(), show: choose }, { key: "on", label: L.col.on }, COL.share(1), { key: "before", label: L.col.before, show: r => pct(r.before) }, COL.amount(),
    { key: "reports", label: L.col.reports, show: r => num(r.reports) }, { key: "bad", label: L.col.bad }, { key: "late", label: L.col.late }
  ], rows, { key: "on", down: true }, r => r.issuer === state.issuer);
  const all = { name: L.everyone, color: "var(--mute)", values: recent().map(mo => shareOf(mo)) };
  const series = state.issuer == null ? [all] : [all, { name: D.names[state.issuer], color: "var(--cra)", values: recent().map(mo => shareOf(mo, state.issuer)) }];
  chart("c-share", recent(), series, pct, L.hShare, 250); legend("l-share", series.toReversed());
  $("clear").hidden = state.issuer == null; if (state.issuer != null) $("clear").textContent = L.clear(D.names[state.issuer]);
  const since = r => (r.known ? "" : "≤\u00a0") + r.since;
  table("t-issues", slim([COL.code(), COL.issuer(), { key: "since", label: L.col.since, show: since, cls: "code" }, COL.amount(), COL.share(0)], r => `${L.col.since} ${since(r)}`), on.filter(r => state.issuer == null || r.issuer === state.issuer), BY_AMOUNT);
}
function draw() {
  L = TEXT[state.lang]; const root = document.documentElement, m = state.month, tab = +(state.tab === "issuers");
  root.lang = L.loc; document.title = L.doc; $("title").textContent = L.tabs[tab]; $("to-story").textContent = L.story; $("to-story").href = "../?lang=" + state.lang;
  const set = { "h-count": "hCount", "p-count": "pCount", "h-in": "hIn", "p-in": "pIn", "h-out": "hOut", "p-out": "pOut", "h-issuers": "hIssuers", "p-issuers": "pIssuers", "h-share": "hShare", "p-share": "pShare", "h-issues": "hIssues", "p-issues": "pIssues", "type-label": "type", "month-label": "month" };
  for (const id in set) $(id).textContent = L[set[id]];
  document.querySelectorAll("[data-tab]").forEach((b, i) => { const mine = b.dataset.tab === state.tab; b.textContent = L.tabs[i]; b.setAttribute("aria-selected", mine); b.tabIndex = mine ? 0 : -1; $("panel-" + b.dataset.tab).hidden = !mine || !D; });
  document.querySelectorAll("[data-type]").forEach(b => { if (!b.dataset.type) b.textContent = L.all; b.setAttribute("aria-pressed", b.dataset.type === state.type); });
  document.querySelectorAll("[data-lang-set]").forEach(b => b.setAttribute("aria-pressed", b.dataset.langSet === state.lang));
  $("prev").setAttribute("aria-label", L.prev); $("next").setAttribute("aria-label", L.next);
  $("foot").replaceChildren(...L.foot(D?.checked && day(D.checked, { dateStyle: "long" })).map(t => h("p", {}, t)));
  $("tools").hidden = !D; if (!D) return;
  $("month").replaceChildren(...D.months.toReversed().map(x => h("option", { value: x }, monthName(x)))); $("month").value = m;
  $("prev").disabled = m === D.months[0]; $("next").disabled = m === D.months.at(-1);
  const rows = reportsOf(m), n = sum(rows, r => r.reports), usable = sum(rows, r => r.usable), kind = state.type || L.both, long = monthName(m, true), name = long[0].toUpperCase() + long.slice(1);
  $("note").textContent = tab ? L.noteIssuers(name, num(usable), num(n), kind, n - usable ? num(n - usable) : "", num(sum(rows, r => r.late))) : L.noteAlerts(name, num(n), kind);
  const notices = state.type === "CRI" ? [] : [m < "2023-12" && L.thousands, m >= "2025-09" && m <= "2026-03" && L.mirrored].filter(Boolean);
  $("notices").replaceChildren(...notices.map(t => h("p", { class: "notice" }, t)));
  tab ? drawIssuers() : drawAlerts();
}

/* ---------- state ---------- */
function go(next) {
  Object.assign(state, next);
  const q = new URLSearchParams({ lang: state.lang, tab: state.tab });
  if (state.type) q.set("type", state.type); if (D && state.month !== D.latest) q.set("month", state.month); if (state.issuer != null) q.set("issuer", D.issuers[state.issuer]);
  try { history.replaceState(null, "", "?" + q); } catch {}
  if ("lang" in next) try { localStorage.setItem("lang", state.lang); } catch {}
  draw();
}
const asked = new URLSearchParams(location.search);
let saved; try { saved = localStorage.getItem("lang"); } catch {}
state.lang = [asked.get("lang"), saved].find(x => x in TEXT) || "pt";
if (asked.get("tab") === "issuers") state.tab = "issuers";
if (["CRI", "CRA"].includes(asked.get("type"))) state.type = asked.get("type");
draw(); $("status").textContent = L.loading;
document.querySelectorAll("[data-tab]").forEach(b => b.addEventListener("click", () => go({ tab: b.dataset.tab })));
$("tabs").addEventListener("keydown", e => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { go({ tab: state.tab === "alerts" ? "issuers" : "alerts" }); $("tab-" + state.tab).focus(); } });
document.querySelectorAll("[data-type]").forEach(b => b.addEventListener("click", () => go({ type: b.dataset.type })));
document.querySelectorAll("[data-lang-set]").forEach(b => b.addEventListener("click", () => go({ lang: b.dataset.langSet })));
$("month").addEventListener("change", e => go({ month: e.target.value }));
$("prev").addEventListener("click", () => go({ month: D.months[D.months.indexOf(state.month) - 1] }));
$("next").addEventListener("click", () => go({ month: D.months[D.months.indexOf(state.month) + 1] }));
$("clear").addEventListener("click", () => { go({ issuer: null }); $("t-issues").focus(); });
let width = innerWidth, timer;
addEventListener("resize", () => { if (innerWidth === width) return; width = innerWidth; clearTimeout(timer); timer = setTimeout(draw, 150); });
fetch("data.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => {
  const names = d.issuers.map(readable), byMonth = Object.fromEntries(d.months.map(m => [m, { reports: [], alerts: [] }]));
  for (const [m, issuer, type, reports, usable, late] of d.reports) byMonth[d.months[m]].reports.push({ issuer, type, reports, usable, late });
  for (const [m, issuer, type, code, move, amount, share, since, known] of d.alerts) byMonth[d.months[m]].alerts.push({ issuer, name: names[issuer], type, code, move, amount, share, since, known });
  D = { ...d, names, byMonth }; state.month = d.months.includes(asked.get("month")) ? asked.get("month") : d.latest;
  const i = d.issuers.indexOf(asked.get("issuer")); state.issuer = i >= 0 ? i : null;
  $("status").hidden = true; draw();
}).catch(e => { console.error(e); if (!D) $("status").textContent = L.failed; });
