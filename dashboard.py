"""Render the signals into a single self-contained HTML dashboard (works offline, no external files)."""
import json

TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KMI-30 Signals</title>
<style>
:root{
  --bg:#f5f6f8;--panel:#fff;--text:#16181d;--muted:#5d6472;--line:#e3e6eb;--soft:#f0f2f5;
  --buy:#0f8a4b;--buy-bg:#e5f5ec;--sell:#c62f2f;--sell-bg:#fbe9e9;--hold:#2563c9;--hold-bg:#e7effb;
  --watch:#b26a00;--watch-bg:#fdf2dd;--wait:#5d6472;--wait-bg:#eef0f3;--avoid:#8a4b4b;--avoid-bg:#f5ecec;
  --price:#1d4ed8;--s50:#d97706;--s200:#7c3aed;
}
@media (prefers-color-scheme:dark){:root{
  --bg:#0f1115;--panel:#181b21;--text:#e8eaee;--muted:#9aa2b1;--line:#2a2f38;--soft:#20242c;
  --buy:#3ccf7f;--buy-bg:#123222;--sell:#ff6b6b;--sell-bg:#3a1717;--hold:#6ea2ff;--hold-bg:#16233d;
  --watch:#f2b14c;--watch-bg:#3a2a10;--wait:#9aa2b1;--wait-bg:#22262e;--avoid:#d49a9a;--avoid-bg:#2c1f1f;
  --price:#7aa7ff;--s50:#f5a524;--s200:#b18cff;
}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 -apple-system,"Segoe UI",Roboto,Arial,sans-serif}
.wrap{max-width:1200px;margin:0 auto;padding:20px 16px 48px}
header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:12px;margin-bottom:16px}
h1{font-size:22px;margin:0}
h2{font-size:16px;margin:28px 0 10px}
.sub{color:var(--muted);font-size:13px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
.warn{background:var(--watch-bg);color:var(--watch);border-radius:10px;padding:10px 14px;margin-bottom:12px;font-size:13px}
.market{display:grid;grid-template-columns:1fr 1.3fr;gap:16px;align-items:center}
.market>*,.grid2>*,.cards>*{min-width:0}
body{overflow-x:hidden}
.regime{font-size:20px;font-weight:700}
.stats{display:flex;flex-wrap:wrap;gap:18px;margin-top:10px}
.stat b{display:block;font-size:16px}
.stat span{color:var(--muted);font-size:12px}
.counts{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-top:16px}
.count{border-radius:10px;padding:10px 12px;cursor:pointer;border:2px solid transparent}
.count b{font-size:22px;display:block}
.count.active{border-color:currentColor}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-left:5px solid var(--c);border-radius:12px;padding:14px;cursor:pointer}
.card:hover{box-shadow:0 2px 10px rgba(0,0,0,.08)}
.card-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.sym{font-weight:700;font-size:17px}
.name{color:var(--muted);font-size:12px}
.badge{display:inline-block;font-weight:700;font-size:12px;padding:3px 9px;border-radius:99px;color:var(--c);background:var(--cb)}
.card ul{margin:8px 0 8px 18px;padding:0}
.card li{margin:2px 0}
.kv{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px}
.kv span{color:var(--muted)}
.empty{color:var(--muted);padding:14px;background:var(--panel);border:1px dashed var(--line);border-radius:12px}
.s-BUY{--c:var(--buy);--cb:var(--buy-bg)}.s-SELL{--c:var(--sell);--cb:var(--sell-bg)}
.s-HOLD{--c:var(--hold);--cb:var(--hold-bg)}.s-WATCH{--c:var(--watch);--cb:var(--watch-bg)}
.s-WAIT{--c:var(--wait);--cb:var(--wait-bg)}.s-AVOID{--c:var(--avoid);--cb:var(--avoid-bg)}
.count.s-BUY,.count.s-SELL,.count.s-HOLD,.count.s-WATCH,.count.s-WAIT,.count.s-AVOID{color:var(--c);background:var(--cb)}
.tablewrap{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%;min-width:900px}
th,td{padding:9px 10px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th{font-size:12px;color:var(--muted);font-weight:600;cursor:pointer;user-select:none;position:sticky;top:0;background:var(--panel)}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr{cursor:pointer}
tbody tr:hover{background:var(--soft)}
.pos{color:var(--buy)}.neg{color:var(--sell)}
.bar{display:inline-block;height:6px;border-radius:3px;background:var(--hold);vertical-align:middle;margin-right:6px}
dialog{border:none;border-radius:14px;padding:0;width:min(920px,96vw);background:var(--panel);color:var(--text)}
dialog::backdrop{background:rgba(0,0,0,.5)}
.dlg{padding:18px}
.dlg-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.close{border:none;background:var(--soft);color:var(--text);border-radius:8px;padding:6px 12px;cursor:pointer;font-size:14px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:12px}
.mini th,.mini td{padding:5px 8px;font-size:12px}
.mini table{min-width:0}
.legend{display:flex;gap:14px;font-size:12px;color:var(--muted);margin:4px 0}
.legend i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:4px}
svg text{fill:var(--muted);font-size:10px}
.foot{color:var(--muted);font-size:12px;margin-top:28px}
.foot li{margin:3px 0}
.hold-sum{display:flex;flex-wrap:wrap;gap:10px 22px;margin:4px 0 12px}
.hold-sum b{display:block;font-size:18px}
.hold-sum span{color:var(--muted);font-size:12px}
.hrow{display:grid;grid-template-columns:auto 1fr auto;gap:2px 12px;padding:10px 12px;border-top:1px solid var(--line);border-left:4px solid var(--c)}
.hrow[data-sym]{cursor:pointer}
.hrow .why{grid-column:1/-1;color:var(--muted);font-size:12px}
.h-EXIT{--c:var(--sell);--cb:var(--sell-bg)}.h-WEAK{--c:var(--watch);--cb:var(--watch-bg)}.h-HOLD{--c:var(--buy);--cb:var(--buy-bg)}
.unlock{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.unlock input[type=password]{padding:9px 12px;border-radius:8px;border:1px solid var(--line);background:var(--soft);color:var(--text);font-size:15px;min-width:0;flex:1 1 180px}
.btn{border:none;border-radius:8px;padding:9px 16px;background:var(--hold);color:#fff;font-weight:600;cursor:pointer;font-size:14px}
.linkbtn{border:none;background:none;color:var(--muted);text-decoration:underline;cursor:pointer;font-size:12px;padding:0}
@media (max-width:760px){.market,.grid2{grid-template-columns:1fr}.counts{grid-template-columns:repeat(3,1fr)}.cards{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div><h1>KMI-30 Shariah Stock Signals</h1>
  <div class="sub">Signals based on close of <b id="asof"></b> &middot; generated <span id="gen"></span></div></div>
  <div class="sub" id="live"></div>
</header>
<div id="warnings"></div>

<div class="panel market">
  <div>
    <div class="sub">Market regime (KMI-30 index)</div>
    <div class="regime" id="regime"></div>
    <div class="sub" id="regime-note"></div>
    <div class="stats" id="mstats"></div>
  </div>
  <div><div class="legend"><span><i style="background:var(--price)"></i>KMI-30</span><span><i style="background:var(--s50)"></i>50-day avg</span><span><i style="background:var(--s200)"></i>200-day avg</span></div><div id="mchart"></div></div>
</div>

<div class="counts" id="counts"></div>

<div id="myhold-wrap"><h2>&#128188; My holdings <span class="sub">(private &middot; password protected)</span></h2>
<div class="panel" id="myhold"></div></div>

<h2>&#128276; Action alerts</h2>
<div class="cards" id="alerts"></div>

<h2>Open positions (HOLD) &mdash; keep an eye on the stop level</h2>
<div class="cards" id="holds"></div>

<h2>All KMI-30 stocks <span class="sub" id="filterlabel"></span></h2>
<div class="tablewrap"><table id="tbl"><thead><tr>
<th data-k="symbol">Stock</th><th data-k="status">Signal</th><th data-k="close">Last close</th>
<th data-k="live_chg">Today</th><th data-k="ret_1m">1M</th><th data-k="ret_3m">3M</th>
<th data-k="rsi">RSI</th><th data-k="vol_ratio">Vol x</th><th data-k="score">Score</th>
<th data-k="stop">Stop</th><th data-k="bt_wr">Win rate</th><th data-k="bt_pf">Profit factor</th></tr></thead><tbody></tbody></table></div>

<div class="panel foot">
<b>How the signals work</b>
<ul>
<li><b>BUY</b>: stock in an uptrend (price above 50-day avg, 50-day above 200-day), KMI-30 market above its 200-day avg, RSI below 75, and either a <i>breakout</i> above the 20-day high on 1.5&times;+ volume or a <i>MACD bullish crossover</i>. Act at the next session's open; stays listed for 3 sessions unless price runs &gt;3% above entry.</li>
<li><b>SELL</b>: close below the trailing stop (highest close since entry minus 5&times; the average daily move) or below the 100-day average.</li>
<li><b>HOLD</b>: the system is in a trade; <b>WATCH</b>: uptrend and close to a breakout; <b>WAIT</b>: above the 200-day avg but no entry trigger yet; <b>AVOID</b>: downtrend.</li>
<li><b>Confidence</b> comes from how the same rules performed on that stock over the backtest (roughly the last 4 years): High = 5+ trades, profit factor &ge;1.5, win rate &ge;45%; Low = fewer than 3 trades or losing overall.</li>
<li><b>Score</b> (0&ndash;100) ranks overall technical strength: trend, RSI, MACD, volume, 3-month momentum and backtest edge.</li>
<li>Backtest includes ~0.25% costs per side (brokerage, CVT, fees) but not capital gains tax. It uses today's KMI-30 members, which flatters past results slightly (survivorship bias).</li>
<li>Prices are adjusted for bonus shares and splits. Data: PSX data portal (end-of-day). Run after 5 PM for that day's signals.</li>
<li><b>This is a research tool, not financial advice.</b> Past performance does not guarantee future results. Always size positions so a stop-loss hit is affordable.</li>
</ul>
</div>
</div>

<dialog id="dlg"><div class="dlg" id="dlgbody"></div></dialog>

<script>
const D = __DATA__;
const ORDER = {BUY:0,SELL:1,HOLD:2,WATCH:3,WAIT:4,AVOID:5};
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const num = (v, d=2) => v == null ? '–' : Number(v).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const pct = (v, d=1) => v == null ? '–' : `<span class="${v>=0?'pos':'neg'}">${v>=0?'+':''}${(v*100).toFixed(d)}%</span>`;
const S = D.stocks;
S.forEach(s => { s.live_chg = s.live ? s.live.change_pct/100 : null; s.bt_wr = s.backtest.win_rate; s.bt_pf = s.backtest.profit_factor; });

$('#asof').textContent = D.asof;
$('#gen').textContent = D.generated;
if (D.live_note) $('#live').innerHTML = D.live_note;
$('#warnings').innerHTML = D.warnings.length ? `<div class="warn">${D.warnings.map(esc).join('<br>')}</div>` : '';

const M = D.market;
$('#regime').innerHTML = `<span class="${M.label==='Bullish'?'pos':M.label==='Bearish'?'neg':''}">${M.label}</span>`;
$('#regime-note').textContent = M.note;
$('#mstats').innerHTML = [
  ['KMI-30', num(M.close,0)], ['1 month', pct(M.ret_1m)], ['3 months', pct(M.ret_3m)], ['1 year', pct(M.ret_1y)],
  ['Strategy, all trades', `${D.portfolio.trades} trades · ${num(D.portfolio.win_rate*100,0)}% wins · avg ${pct(D.portfolio.avg_ret)}`]
].map(([k,v]) => `<div class="stat"><b>${v}</b><span>${k}</span></div>`).join('');
$('#mchart').innerHTML = chart(M.chart, 170, []);

function chart(c, h, events) {
  const w = 560, padL = 6, padR = 52, padT = 8, padB = 18;
  const vals = [...c.close, ...c.sma50, ...c.sma200].filter(v => v != null);
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi-lo)*0.05 || 1; lo -= pad; hi += pad;
  const n = c.close.length, X = i => padL + i*(w-padL-padR)/(n-1), Y = v => padT + (hi-v)*(h-padT-padB)/(hi-lo);
  const path = arr => { let d='', on=false; arr.forEach((v,i) => { if (v==null) { on=false; return; } d += (on?'L':'M') + X(i).toFixed(1)+','+Y(v).toFixed(1); on=true; }); return d; };
  let g = '';
  for (let k=0; k<=3; k++) { const v = lo + (hi-lo)*k/3; g += `<line x1="${padL}" x2="${w-padR}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${w-padR+4}" y="${Y(v)+3}">${num(v, v>1000?0:1)}</text>`; }
  [0, Math.floor(n/2), n-1].forEach(i => g += `<text x="${X(i)}" y="${h-4}" text-anchor="${i===0?'start':i===n-1?'end':'middle'}">${c.dates[i]}</text>`);
  const idx = Object.fromEntries(c.dates.map((d,i) => [d,i]));
  const marks = events.map(e => { const i = idx[e.date]; if (i==null) return ''; const x = X(i), y = Y(c.close[i]);
    return e.type==='BUY' ? `<path d="M${x},${y+5}l-5,9h10z" fill="var(--buy)"><title>BUY signal ${e.date}</title></path>`
                          : `<path d="M${x},${y-5}l-5,-9h10z" fill="var(--sell)"><title>SELL signal ${e.date}</title></path>`; }).join('');
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img">${g}
    <path d="${path(c.sma200)}" fill="none" stroke="var(--s200)" stroke-width="1.3"/>
    <path d="${path(c.sma50)}" fill="none" stroke="var(--s50)" stroke-width="1.3"/>
    <path d="${path(c.close)}" fill="none" stroke="var(--price)" stroke-width="1.8"/>${marks}</svg>`;
}

const counts = {}; S.forEach(s => counts[s.status] = (counts[s.status]||0)+1);
const LABEL = {BUY:'Buy',SELL:'Sell',HOLD:'Hold',WATCH:'Watch',WAIT:'Wait',AVOID:'Avoid'};
let filter = null;
$('#counts').innerHTML = Object.keys(ORDER).map(k => `<div class="count s-${k}" data-s="${k}"><b>${counts[k]||0}</b>${LABEL[k]}</div>`).join('');
document.querySelectorAll('.count').forEach(el => el.onclick = () => {
  filter = filter === el.dataset.s ? null : el.dataset.s;
  document.querySelectorAll('.count').forEach(x => x.classList.toggle('active', x.dataset.s === filter));
  renderTable();
});

function card(s) {
  const live = s.live && s.live.current ? ` · live ${num(s.live.current)} ${pct(s.live.change_pct/100)}` : '';
  const extra = s.status==='BUY' || s.status==='HOLD'
    ? `<div class="kv"><div><span>Stop-loss</span> <b>${num(s.stop)}</b> (${pct(s.stop_pct)})</div>${s.entry?`<div><span>Entry</span> ${num(s.entry)}</div>`:''}<div><span>Confidence</span> <b>${s.confidence}</b></div></div>`
    : `<div class="kv"><div><span>Confidence</span> <b>${s.confidence}</b></div></div>`;
  return `<div class="card s-${s.status}" data-sym="${s.symbol}">
    <div class="card-top"><div><span class="sym">${s.symbol}</span> <span class="badge">${s.status}</span><div class="name">${esc(s.name)}</div></div>
    <div style="text-align:right"><b>${num(s.close)}</b><div class="name">close ${s.date}${live}</div></div></div>
    <ul>${s.reasons.map(r => `<li>${esc(r)}</li>`).join('')}</ul>${extra}
    <div class="kv" style="margin-top:6px"><div><span>Backtest</span> ${s.backtest.trades} trades, ${s.backtest.win_rate==null?'–':num(s.backtest.win_rate*100,0)+'% wins'}, avg ${pct(s.backtest.avg_ret)}</div></div></div>`;
}
const byScore = (a,b) => b.score - a.score;
const alerts = S.filter(s => s.status==='BUY' || s.status==='SELL').sort((a,b) => ORDER[a.status]-ORDER[b.status] || byScore(a,b));
$('#alerts').innerHTML = alerts.length ? alerts.map(card).join('')
  : `<div class="empty">No new BUY or SELL signals right now. ${M.label==='Bearish' ? 'The market filter is blocking new buys while KMI-30 is below its 200-day average.' : 'Check the WATCH list below for stocks close to a breakout.'}</div>`;
const holds = S.filter(s => s.status==='HOLD').sort(byScore);
$('#holds').innerHTML = holds.length ? holds.map(card).join('') : '<div class="empty">The system has no open positions.</div>';

let sortK = 'status', sortDir = 1;
document.querySelectorAll('th').forEach(th => th.onclick = () => { const k = th.dataset.k; sortDir = sortK===k ? -sortDir : (k==='symbol'||k==='status'?1:-1); sortK = k; renderTable(); });
function renderTable() {
  const rows = S.filter(s => !filter || s.status===filter).sort((a,b) => {
    if (sortK==='status') return sortDir*(ORDER[a.status]-ORDER[b.status]) || byScore(a,b);
    const x = a[sortK], y = b[sortK];
    if (x==null) return 1; if (y==null) return -1;
    return sortDir * (typeof x==='string' ? x.localeCompare(y) : x-y);
  });
  $('#filterlabel').textContent = filter ? `— showing ${LABEL[filter]} only (click the box again to clear)` : '';
  $('#tbl tbody').innerHTML = rows.map(s => `<tr data-sym="${s.symbol}">
    <td><b>${s.symbol}</b> <span class="name">${esc(s.name).slice(0,28)}</span></td>
    <td><span class="badge s-${s.status}">${s.status}</span></td>
    <td>${num(s.close)}</td><td>${pct(s.live_chg,2)}</td><td>${pct(s.ret_1m)}</td><td>${pct(s.ret_3m)}</td>
    <td>${num(s.rsi,0)}</td><td>${num(s.vol_ratio,1)}</td>
    <td><span class="bar" style="width:${s.score*0.4}px"></span>${s.score}</td>
    <td>${s.stop ? num(s.stop) : '–'}</td>
    <td>${s.bt_wr==null?'–':num(s.bt_wr*100,0)+'%'}</td><td>${num(s.bt_pf)}</td></tr>`).join('');
}
renderTable();

document.addEventListener('click', e => {
  const el = e.target.closest('[data-sym]'); if (!el) return;
  const s = S.find(x => x.symbol === el.dataset.sym); if (!s) return;
  const b = s.backtest;
  const trades = s.recent_trades.map(t => `<tr><td>${t.entry_date}</td><td>${num(t.entry_px)}</td><td>${t.exit_date}</td><td>${num(t.exit_px)}</td><td>${t.days}d</td><td>${pct(t.ret)}</td></tr>`).join('');
  $('#dlgbody').innerHTML = `<div class="dlg-head s-${s.status}"><div><span class="sym">${s.symbol}</span> <span class="badge">${s.status}</span> <span class="name">${esc(s.name)}</span>
     <div class="name">Close ${num(s.close)} on ${s.date} · score ${s.score}/100 · confidence ${s.confidence}</div></div><button class="close" onclick="dlg.close()">Close ✕</button></div>
    <div class="legend"><span><i style="background:var(--price)"></i>Price</span><span><i style="background:var(--s50)"></i>50-day avg</span><span><i style="background:var(--s200)"></i>200-day avg</span><span>▲ buy / ▼ sell signals</span></div>
    ${chart(s.chart, 240, s.chart.events)}
    <div class="grid2">
      <div><b>Why ${s.status}</b><ul>${s.reasons.map(r => `<li>${esc(r)}</li>`).join('')}</ul>
        <div class="kv"><div><span>RSI</span> ${num(s.rsi,0)}</div><div><span>MACD</span> ${s.macd_up?'above signal ↑':'below signal ↓'}</div><div><span>Volume</span> ${num(s.vol_ratio,1)}× avg</div>
        <div><span>50-day</span> ${num(s.sma50)}</div><div><span>200-day</span> ${num(s.sma200)}</div>${s.stop?`<div><span>Stop</span> ${num(s.stop)}</div>`:''}</div>
        <div class="kv" style="margin-top:6px"><div><span>1W</span> ${pct(s.ret_1w)}</div><div><span>1M</span> ${pct(s.ret_1m)}</div><div><span>3M</span> ${pct(s.ret_3m)}</div><div><span>1Y</span> ${pct(s.ret_1y)}</div></div>
        ${s.adjustments.length ? `<div class="name" style="margin-top:8px">Adjusted for corporate actions on: ${s.adjustments.map(a=>a.date).join(', ')}</div>` : ''}
      </div>
      <div><b>Backtest of these rules on ${s.symbol}</b> <span class="name">(since ${b.since})</span>
        <div class="kv" style="margin:6px 0"><div><span>Trades</span> ${b.trades}</div><div><span>Win rate</span> ${b.win_rate==null?'–':num(b.win_rate*100,0)+'%'}</div>
        <div><span>Avg trade</span> ${pct(b.avg_ret)}</div><div><span>Avg hold</span> ${num(b.avg_days,0)}d</div><div><span>Profit factor</span> ${num(b.profit_factor)}</div>
        <div><span>Strategy total</span> ${pct(b.total_ret,0)}</div><div><span>Buy &amp; hold</span> ${pct(b.buy_hold,0)}</div></div>
        <div class="mini tablewrap"><table><thead><tr><th>Bought</th><th>Price</th><th>Sold</th><th>Price</th><th>Held</th><th>Return</th></tr></thead><tbody>${trades || '<tr><td colspan="6">No completed trades</td></tr>'}</tbody></table></div>
      </div>
    </div>`;
  dlg.showModal();
});
// ---- private holdings: encrypted on the server, decrypted here with the password ----
const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const cat = (...a) => { const o = new Uint8Array(a.reduce((n,x) => n+x.length, 0)); let i = 0; a.forEach(x => { o.set(x,i); i += x.length; }); return o; };
async function openBox(box, pw) {
  const sub = crypto.subtle, [salt, iv, ct, tag] = ['salt','iv','ct','tag'].map(k => b64(box[k]));
  const base = await sub.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await sub.deriveBits({name:'PBKDF2', hash:'SHA-256', salt, iterations:box.iter}, base, 512));
  const hk = raw => sub.importKey('raw', raw, {name:'HMAC', hash:'SHA-256'}, false, ['sign']);
  const [encKey, macKey] = [await hk(bits.slice(0,32)), await hk(bits.slice(32))];
  const mac = new Uint8Array(await sub.sign('HMAC', macKey, cat(iv, ct)));
  if (mac.length !== tag.length || mac.some((v,i) => v !== tag[i])) throw new Error('wrong password');
  const blocks = await Promise.all(Array.from({length: Math.ceil(ct.length/32)}, (_, n) => {
    const c = new Uint8Array(4); new DataView(c.buffer).setUint32(0, n); return sub.sign('HMAC', encKey, cat(iv, c)); }));
  const ks = cat(...blocks.map(b => new Uint8Array(b)));
  return JSON.parse(new TextDecoder().decode(ct.map((v,i) => v ^ ks[i])));
}
const PWKEY = 'psx-holdings-pw';
const store = {get(){try{return localStorage.getItem(PWKEY)}catch(e){return null}}, set(v){try{localStorage.setItem(PWKEY,v)}catch(e){}}, del(){try{localStorage.removeItem(PWKEY)}catch(e){}}};
function lockedView(msg) {
  $('#myhold').innerHTML = `<div class="sub" style="margin-bottom:8px">${msg || 'Enter your password to see your portfolio. It is remembered on this device.'}</div>
    <form class="unlock" id="unlockf"><input type="password" id="pw" placeholder="Password" autocomplete="current-password"><button class="btn">Unlock</button></form>`;
  $('#unlockf').onsubmit = async e => { e.preventDefault(); await unlock($('#pw').value, true); };
}
async function unlock(pw, remember) {
  try { const P = await openBox(D.holdings, pw); if (remember) store.set(pw); renderHoldings(Array.isArray(P) ? P : P.holdings, P.cash || 0); }
  catch (e) { store.del(); lockedView(e.message === 'wrong password' ? '<span class="neg">Wrong password - try again.</span>' : 'Could not unlock on this browser.'); }
}
function renderHoldings(H, cash) {
  const val = H.reduce((a,h) => a+h.value, 0), cost = H.reduce((a,h) => a+h.cost_val, 0);
  const ord = {EXIT:0, WEAK:1, HOLD:2}, cnt = s => H.filter(h => h.status===s).length;
  H.sort((a,b) => ord[a.status]-ord[b.status] || a.pl_pct-b.pl_pct);
  $('#myhold').innerHTML = `<div class="hold-sum">
      <div><b>Rs ${num(val+cash,0)}</b><span>Net worth</span></div>
      ${cash ? `<div><b>Rs ${num(cash,0)}</b><span>Cash (${num(100*cash/(val+cash),0)}%)</span></div>` : ''}
      <div><b>Rs ${num(val,0)}</b><span>In stocks</span></div>
      <div><b>${pct(cost ? val/cost-1 : 0)}</b><span>Total P/L</span></div>
      <div><b><span class="${val>=cost?'pos':'neg'}">Rs ${val>=cost?'+':''}${num(val-cost,0)}</span></b><span>Profit / loss</span></div>
      <div><b><span class="neg">${cnt('EXIT')}</span> · <span style="color:var(--watch)">${cnt('WEAK')}</span> · <span class="pos">${cnt('HOLD')}</span></b><span>Exit · Weak · Hold</span></div></div>
    ${H.map(h => `<div class="hrow h-${h.status}" ${S.some(s => s.symbol===h.symbol) ? `data-sym="${h.symbol}"` : ''}>
      <div><b>${esc(h.symbol)}</b> <span class="badge">${h.status}</span><div class="name">${num(h.qty,0)} @ ${num(h.cost)}</div></div>
      <div style="text-align:right"><b>${num(h.close)}</b><div class="name">value ${num(h.value,0)}</div></div>
      <div style="text-align:right">${pct(h.pl_pct)}<div class="name">${h.pl>=0?'+':''}${num(h.pl,0)}</div></div>
      <div class="why">${esc(h.reasons.join(' · '))}${h.stop && h.status!=='EXIT' ? ` · <b>exit if it closes below ${num(h.stop)}</b>` : ''}</div></div>`).join('')}
    <div class="sub" style="margin-top:10px">EXIT = below 100- &amp; 200-day averages (downtrend) · WEAK = trend weakening · HOLD = uptrend. Prices: close of ${H[0] ? H[0].date : ''}.
    <button class="linkbtn" id="lockbtn">Lock / forget password on this device</button></div>`;
  $('#lockbtn').onclick = () => { store.del(); lockedView(); };
}
if (!D.holdings) $('#myhold-wrap').remove();
else if (!window.crypto || !crypto.subtle) $('#myhold').textContent = 'This browser cannot decrypt holdings (needs HTTPS).';
else if (store.get()) unlock(store.get(), false); else lockedView();
</script>
</body>
</html>
"""


def render(payload, path):
    data = json.dumps(payload, separators=(",", ":"), default=lambda v: None).replace("</", "<\\/")
    with open(path, "w", encoding="utf-8") as f:
        f.write(TEMPLATE.replace("__DATA__", data))
