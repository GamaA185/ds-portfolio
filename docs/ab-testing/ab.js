(function () {
  'use strict';

  const K = window.PortfolioKit;
  const $ = (id) => document.getElementById(id);
  const INK = '#111820';
  const RED = '#B91C1C';
  const MUTED = '#42505F';
  const PT = (v, d) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });

  /* ---------- Estatística ---------- */
  function erf(x) {
    const s = x < 0 ? -1 : 1;
    x = Math.abs(x);
    const t = 1 / (1 + 0.3275911 * x);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
    return s * y;
  }
  function erfc(x) {
    // série de fração contínua para cauda precisa
    if (x < 3) return 1 - erf(x);
    let f = 0;
    for (let k = 60; k >= 1; k--) f = k / 2 / (x + f);
    return Math.exp(-x * x) / (Math.sqrt(Math.PI) * (x + f));
  }
  const cdf = (z) => 0.5 * erfc(-z / Math.SQRT2);
  function qnorm(p) {
    // Acklam
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
    const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
    const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
    const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    const pl = 0.02425;
    let q, r;
    if (p < pl) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    if (p > 1 - pl) { q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    q = p - 0.5; r = q * q;
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
  }
  const pdf = (x, m, s) => Math.exp(-0.5 * ((x - m) / s) ** 2) / (s * Math.sqrt(2 * Math.PI));

  function fmtP(p) {
    if (p < 0.0001) return '< 0,0001';
    return PT(p, p < 0.01 ? 4 : 3);
  }

  /* ---------- Calculadora ---------- */
  const PRESETS = {
    lift: { na: 14751, ca: 10, nb: 14751, cb: 11, alpha: 0.05 },
    aa: { na: 5000, ca: 10, nb: 5000, cb: 10.1, alpha: 0.05 },
    srm: { na: 15000, ca: 10, nb: 13500, cb: 10.6, alpha: 0.05 },
  };

  function readInputs() {
    const num = (id, fb) => {
      const v = parseFloat($(id).value);
      return Number.isFinite(v) ? v : fb;
    };
    return {
      na: Math.max(10, num('in-na', 10)),
      nb: Math.max(10, num('in-nb', 10)),
      pa: Math.min(0.999, Math.max(0.0001, num('in-ca', 10) / 100)),
      pb: Math.min(0.999, Math.max(0.0001, num('in-cb', 10) / 100)),
      alpha: Math.min(0.2, Math.max(0.001, num('in-alpha', 0.05))),
    };
  }

  function updateCalc() {
    const { na, nb, pa, pb, alpha } = readInputs();

    // SRM: qui-quadrado gl=1 contra 50/50
    const tot = na + nb;
    const chi = (na - nb) ** 2 / tot;
    const pSrm = erfc(Math.sqrt(chi / 2));
    const bar = $('srm-bar');
    const tag = $('srm-tag');
    bar.className = 'srm-bar';
    let level = 'ok';
    if (pSrm < 0.001) level = 'danger';
    else if (pSrm < 0.01) level = 'warn';
    const texts = {
      ok: ['Íntegro', 'Divisão compatível com o sorteio 50/50.'],
      warn: ['Alerta', 'Divisão suspeita. Investigue o sorteio antes de confiar no lift.'],
      danger: ['Crítico', 'Sample ratio mismatch: descarte o lift até achar a causa.'],
    };
    if (level !== 'ok') bar.classList.add('is-' + level);
    tag.className = 'status-tag ' + level;
    tag.textContent = texts[level][0];
    $('srm-text').textContent = texts[level][1];
    $('srm-p').textContent = pSrm < 1e-12 ? '< 1e-12' : (pSrm < 0.0001 ? pSrm.toExponential(2).replace('.', ',') : PT(pSrm, 4));

    // z-test (pooled)
    const diff = pb - pa;
    const pp = (pa * na + pb * nb) / tot;
    const sePool = Math.sqrt(pp * (1 - pp) * (1 / na + 1 / nb));
    const z = diff / sePool;
    const pval = 2 * (1 - cdf(Math.abs(z)));
    const seU = Math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb);
    const zc = qnorm(1 - alpha / 2);
    const lo = (diff - zc * seU) * 100;
    const hi = (diff + zc * seU) * 100;
    const lift = diff / pa;

    $('kpi-lift').textContent = (lift >= 0 ? '+' : '') + PT(lift * 100, 2) + '%';
    const kp = $('kpi-p');
    kp.textContent = fmtP(pval);
    kp.className = 'kpi-val' + (pval < alpha ? ' is-positive' : '');
    $('kpi-p-note').textContent = pval < alpha ? 'significativo em α = ' + PT(alpha, 3) : 'não significativo em α = ' + PT(alpha, 3);
    $('kpi-ci-label').textContent = 'IC ' + PT((1 - alpha) * 100, 1).replace(',0', '') + '%';
    $('kpi-ci').textContent = '[' + PT(lo, 2) + '; ' + PT(hi, 2) + ']';

    // Posterior Beta(1+x, 1+n-x), aproximação normal
    const post = (p, n) => {
      const a = 1 + p * n, b = 1 + (1 - p) * n;
      return { m: a / (a + b), s: Math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1))) };
    };
    const A = post(pa, na), B = post(pb, nb);
    const pba = cdf((B.m - A.m) / Math.sqrt(A.s ** 2 + B.s ** 2));
    $('kpi-pba').textContent = PT(pba * 100, 1) + '%';

    const lo0 = Math.min(A.m - 4 * A.s, B.m - 4 * B.s);
    const hi0 = Math.max(A.m + 4 * A.s, B.m + 4 * B.s);
    const xs = [], ya = [], yb = [];
    for (let i = 0; i <= 240; i++) {
      const x = lo0 + (hi0 - lo0) * i / 240;
      xs.push(x * 100);
      ya.push(pdf(x, A.m, A.s));
      yb.push(pdf(x, B.m, B.s));
    }
    K.renderPlot('chart-posterior', [
      { x: xs, y: ya, type: 'scatter', mode: 'lines', name: 'Variante A', line: { color: MUTED, width: 2 }, fill: 'tozeroy', fillcolor: 'rgba(66,80,95,0.16)', hovertemplate: 'A %{x:.2f}%<extra></extra>' },
      { x: xs, y: yb, type: 'scatter', mode: 'lines', name: 'Variante B', line: { color: RED, width: 2 }, fill: 'tozeroy', fillcolor: 'rgba(185,28,28,0.14)', hovertemplate: 'B %{x:.2f}%<extra></extra>' },
    ], {
      xaxis: { title: { text: 'Taxa de conversão (%)' }, ticksuffix: '%' },
      yaxis: { showticklabels: false, title: { text: 'Densidade' }, zeroline: false },
      legend: { orientation: 'h', x: 0, y: 1.12 },
      margin: { l: 40, t: 24 },
      height: 300,
    });
  }

  function applyPreset(key) {
    const p = PRESETS[key];
    $('in-na').value = p.na;
    $('in-ca').value = p.ca.toFixed(2);
    $('in-nb').value = p.nb;
    $('in-cb').value = p.cb.toFixed(2);
    $('in-alpha').value = p.alpha;
    document.querySelectorAll('[data-preset]').forEach((b) => b.classList.toggle('is-active', b.dataset.preset === key));
    updateCalc();
  }

  /* ---------- CUPED ---------- */
  let mcReduction = 0.489763;

  function updateCuped() {
    const rho = parseFloat($('sl-rho').value);
    const n = Math.max(100, parseFloat($('in-n').value) || 2000);
    $('val-rho').textContent = PT(rho, 2);
    const red = rho * rho;
    const ess = 1 / (1 - red);
    $('st-red').textContent = PT(red * 100, 2) + '%';
    $('st-ess').textContent = PT(ess, 4) + '×';
    $('st-mc').textContent = PT(mcReduction * 100, 2) + '%';
    $('cuped-hint').textContent = 'N efetivo equivalente: ' + Math.round(n * ess).toLocaleString('pt-BR');

    const base = 1.96 * Math.sqrt(2 / n); // meia-largura em unidades de σ
    const xs = [], yc = [], yb = [];
    for (let r = 0; r <= 0.95001; r += 0.01) {
      xs.push(r);
      yb.push(base);
      yc.push(base * Math.sqrt(1 - r * r));
    }
    const cur = base * Math.sqrt(1 - red);
    K.renderPlot('chart-cuped', [
      { x: xs, y: yb, mode: 'lines', name: 'Sem CUPED', line: { color: MUTED, width: 2, dash: 'dash' }, hovertemplate: 'ρ %{x:.2f}: %{y:.4f} σ<extra>Sem CUPED</extra>' },
      { x: xs, y: yc, mode: 'lines', name: 'Com CUPED', line: { color: INK, width: 2 }, hovertemplate: 'ρ %{x:.2f}: %{y:.4f} σ<extra>Com CUPED</extra>' },
      { x: [rho, rho], y: [cur, base], mode: 'lines', showlegend: false, line: { color: RED, width: 2 }, hoverinfo: 'skip' },
      { x: [rho], y: [cur], mode: 'markers', showlegend: false, marker: { color: RED, size: 9 }, hovertemplate: 'ρ ' + PT(rho, 2) + ': ' + PT(cur, 4) + ' σ<extra>Atual</extra>' },
    ], {
      xaxis: { title: { text: 'Correlação ρ' }, range: [0, 0.96] },
      yaxis: { title: { text: 'Meia-largura do IC (σ)', standoff: 10 }, rangemode: 'tozero' },
      legend: { orientation: 'h', x: 0, y: 1.2 },
      margin: { l: 64, t: 30, b: 44 },
      height: 230,
    });
  }

  /* ---------- Sequencial & Monte Carlo ---------- */
  let seqData = null;

  function renderSeq(d) {
    seqData = d;
    const narrow = window.innerWidth < 540;
    const bounds = d.peeking.obf_boundaries;
    const looks = bounds.map((_, i) => 'Olhada ' + (i + 1));
    K.renderPlot('chart-obf', [
      { x: looks, y: bounds, type: 'bar', name: 'O\'Brien-Fleming', marker: { color: INK }, text: bounds.map((b) => PT(b, 3)), textposition: 'outside', cliponaxis: false, hovertemplate: '%{x}: z = %{y:.3f}<extra></extra>' },
      { x: looks, y: bounds.map(() => 1.96), type: 'scatter', mode: 'lines', name: 'Fixo 1,96 (espiar)', line: { color: RED, width: 2, dash: 'dash' }, hovertemplate: 'z = 1,96<extra></extra>' },
    ], {
      yaxis: { title: { text: 'Fronteira z' }, range: [0, narrow ? 5.6 : 5.2] },
      legend: { orientation: 'h', x: 0, y: narrow ? 1.18 : 1.14, yanchor: 'bottom' },
      margin: { l: 52, t: narrow ? 54 : 34, b: 40 },
      height: narrow ? 320 : 310,
    });

    const pc = (v) => PT(v * 100, 3) + '%';
    const rows = [
      ['Erro tipo I em A/A (n = 5.000 por braço)', pc(d.aa_type1.type1_error), '5,000%', false],
      ['Poder com n = ' + K.fmt.int(d.power.n_per_arm) + ' por braço', pc(d.power.empirical_power), '80,000%', false],
      ['Espiar 5 vezes com α = 5% fixo', pc(d.peeking.naive_type1), '5,000%', true],
      ['Espiar 5 vezes com fronteira OBF', pc(d.peeking.obf_type1), '5,000%', false],
      ['Redução de variância CUPED (ρ = 0,70)', pc(d.cuped.empirical_reduction), pc(d.cuped.theoretical_reduction), false],
    ];
    $('tbody-mc').innerHTML = rows.map((r) =>
      '<tr><td>' + r[0] + '</td><td class="num' + (r[3] ? ' is-accent' : '') + '">' + r[1] + '</td><td class="num">' + r[2] + '</td></tr>'
    ).join('');
  }

  /* ---------- Init ---------- */
  function init() {
    K.renderNav('ab', '..');
    K.renderFooter('..', { href: '../macro/', label: 'Macro BR' }, { href: '../rag-eval/', label: 'RAG Eval' });

    document.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => applyPreset(b.dataset.preset)));
    ['in-na', 'in-ca', 'in-nb', 'in-cb', 'in-alpha'].forEach((id) => $(id).addEventListener('input', () => {
      document.querySelectorAll('[data-preset]').forEach((b) => b.classList.remove('is-active'));
      updateCalc();
    }));
    $('sl-rho').addEventListener('input', updateCuped);
    $('in-n').addEventListener('input', updateCuped);

    updateCalc();
    updateCuped();

    K.loadData('../data/portfolio_data.json').then((data) => {
      const d = data.ab_testing;
      mcReduction = d.cuped.empirical_reduction;
      renderSeq(d);
      updateCuped();
    }).catch((err) => {
      $('tbody-mc').innerHTML = '<tr><td colspan="3">' + err.message + '</td></tr>';
    });

    let t;
    window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { updateCalc(); updateCuped(); if (seqData) renderSeq(seqData); }, 200); });
  }

  function boot() {
    if (!window.PortfolioKit || typeof Plotly === 'undefined') return setTimeout(boot, 40);
    init();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
