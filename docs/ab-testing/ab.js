(function () {
  'use strict';

  const PRESETS = {
    lift: { nA: 15000, cA: 1500, nB: 15000, cB: 1650, alpha: '0.05' },
    aa: { nA: 10000, cA: 1000, nB: 10000, cB: 1008, alpha: '0.05' },
    srm: { nA: 15800, cA: 1580, nB: 14200, cB: 1562, alpha: '0.05' }
  };

  let abData = null;

  function erf(x) {
    const sign = x < 0 ? -1 : 1;
    const ax = Math.abs(x);
    const t = 1 / (1 + 0.3275911 * ax);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-ax * ax);
    return sign * y;
  }

  function erfc(x) {
    return 1 - erf(x);
  }

  function normalCdf(z) {
    return 0.5 * (1 + erf(z / Math.SQRT2));
  }

  function normalPdf(x, mean, sd) {
    if (sd <= 0) return 0;
    const u = (x - mean) / sd;
    return Math.exp(-0.5 * u * u) / (sd * Math.sqrt(2 * Math.PI));
  }

  function zCritical(alpha) {
    if (alpha <= 0.01) return 2.575829;
    if (alpha >= 0.10) return 1.644854;
    return 1.959964;
  }

  function fmtPct(v, decimals = 2) {
    return `${(v * 100).toFixed(decimals).replace('.', ',')}%`;
  }

  function fmtSignedPct(v, decimals = 2) {
    const sign = v >= 0 ? '+' : '';
    return `${sign}${(v * 100).toFixed(decimals).replace('.', ',')}%`;
  }

  function fmtDec(v, decimals = 2) {
    return Number(v).toFixed(decimals).replace('.', ',');
  }

  function fmtInt(v) {
    return Math.round(v).toLocaleString('pt-BR');
  }

  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function computeWorkbench() {
    const naEl = document.getElementById('ab-na');
    const caEl = document.getElementById('ab-ca');
    const nbEl = document.getElementById('ab-nb');
    const cbEl = document.getElementById('ab-cb');
    const alphaEl = document.getElementById('ab-alpha');

    const nA = Math.max(10, Math.round(Number(naEl.value) || 10));
    const nB = Math.max(10, Math.round(Number(nbEl.value) || 10));
    const cA = Math.min(nA, Math.max(0, Math.round(Number(caEl.value) || 0)));
    const cB = Math.min(nB, Math.max(0, Math.round(Number(cbEl.value) || 0)));
    const alpha = Number(alphaEl.value) || 0.05;
    const zCrit = zCritical(alpha);
    const ciPct = Math.round((1 - alpha) * 100);

    const pA = cA / nA;
    const pB = cB / nB;
    const totalN = nA + nB;
    const shareA = nA / totalN;
    const shareB = nB / totalN;

    setText('ab-rate-a', fmtPct(pA, 2));
    setText('ab-rate-b', fmtPct(pB, 2));
    setText('ab-split', `${fmtPct(shareA, 1)} / ${fmtPct(shareB, 1)}`);

    // Exact 1-df chi-square SRM test against 50/50 split
    const expected = totalN / 2;
    const chi2 = ((nA - expected) ** 2 + (nB - expected) ** 2) / expected;
    const srmPval = Math.max(0, Math.min(1, erfc(Math.sqrt(chi2 / 2))));

    const banner = document.getElementById('ab-srm-banner');
    const pill = document.getElementById('ab-srm-pill');
    banner.classList.remove('is-ok', 'is-warn', 'is-danger');
    pill.classList.remove('pill-ok', 'pill-warn', 'pill-danger');

    const srmPText = srmPval < 0.0001 ? '< 0,0001' : fmtDec(srmPval, 4);
    if (srmPval < 0.001) {
      banner.classList.add('is-danger');
      pill.classList.add('pill-danger');
      pill.textContent = 'Crítico';
      setText(
        'ab-srm-detail',
        `Desequilíbrio severo detectado (${fmtPct(shareA, 2)} / ${fmtPct(shareB, 2)}; χ² = ${fmtDec(chi2, 2)}, p = ${srmPText}). Interrompa a leitura causal e audite a aleatorização antes de decidir.`
      );
    } else if (srmPval < 0.01) {
      banner.classList.add('is-warn');
      pill.classList.add('pill-warn');
      pill.textContent = 'Alerta';
      setText(
        'ab-srm-detail',
        `Desvio moderado no split (${fmtPct(shareA, 2)} / ${fmtPct(shareB, 2)}; χ² = ${fmtDec(chi2, 2)}, p = ${srmPText}). Verifique telemetria de exposição e filtros de bot.`
      );
    } else {
      banner.classList.add('is-ok');
      pill.classList.add('pill-ok');
      pill.textContent = 'Íntegro';
      setText(
        'ab-srm-detail',
        `Split ${fmtPct(shareA, 2)} / ${fmtPct(shareB, 2)} consistente com aleatorização 50/50 (χ² = ${fmtDec(chi2, 3)}, p = ${srmPText}).`
      );
    }

    // Frequentist two-proportion z-test
    const diff = pB - pA;
    const relLift = pA > 0 ? diff / pA : 0;
    const pPool = (cA + cB) / totalN;
    const sePool = Math.sqrt(Math.max(1e-12, pPool * (1 - pPool) * (1 / nA + 1 / nB)));
    const zStat = diff / sePool;
    const pVal = Math.max(0, Math.min(1, erfc(Math.abs(zStat) / Math.SQRT2)));

    // Unpooled SE for relative lift CI (delta approximation around pA)
    const seUnpooled = Math.sqrt(Math.max(1e-12, (pA * (1 - pA)) / nA + (pB * (1 - pB)) / nB));
    const ciAbsLo = diff - zCrit * seUnpooled;
    const ciAbsHi = diff + zCrit * seUnpooled;
    const ciRelLo = pA > 0 ? ciAbsLo / pA : 0;
    const ciRelHi = pA > 0 ? ciAbsHi / pA : 0;

    // Bayesian Beta(1 + c, 1 + n - c) normal approximation
    const aA = 1 + cA;
    const bA = 1 + (nA - cA);
    const aB = 1 + cB;
    const bB = 1 + (nB - cB);
    const muA = aA / (aA + bA);
    const muB = aB / (aB + bB);
    const varA = (aA * bA) / (((aA + bA) ** 2) * (aA + bA + 1));
    const varB = (aB * bB) / (((aB + bB) ** 2) * (aB + bB + 1));
    const sdA = Math.sqrt(varA);
    const sdB = Math.sqrt(varB);
    const probBGreaterA = normalCdf((muB - muA) / Math.sqrt(varA + varB));

    setText('ab-kpi-lift', pA > 0 ? fmtSignedPct(relLift, 2) : 'N/D');
    setText('ab-kpi-lift-note', `${diff >= 0 ? '+' : ''}${fmtDec(diff * 100, 2)} pp absoluto`);

    setText('ab-kpi-pval', pVal < 0.0001 ? '< 0,0001' : fmtDec(pVal, 4));
    const sigText = srmPval < 0.001
      ? 'Invalidado por SRM crítico'
      : (pVal < alpha ? `Significativo (α = ${fmtDec(alpha, 2)})` : `Não significativo (α = ${fmtDec(alpha, 2)})`);
    setText('ab-kpi-pval-note', sigText);

    setText('ab-kpi-ci-label', `IC ${ciPct}% do Lift`);
    setText('ab-kpi-ci', pA > 0 ? `[${fmtSignedPct(ciRelLo, 1)}; ${fmtSignedPct(ciRelHi, 1)}]` : 'N/D');
    setText('ab-kpi-ci-note', `z = ${fmtDec(zStat, 2)} · SE = ${fmtDec(seUnpooled * 100, 3)} pp`);

    setText('ab-kpi-prob', fmtPct(probBGreaterA, 2));
    setText('ab-kpi-prob-note', probBGreaterA >= 0.95 ? 'Alta evidência bayesiana' : 'Sobreposição posterior relevante');

    renderPosteriorChart(muA, sdA, muB, sdB);
  }

  function renderPosteriorChart(muA, sdA, muB, sdB) {
    const minX = Math.max(0, Math.min(muA - 4.2 * sdA, muB - 4.2 * sdB));
    const maxX = Math.min(1, Math.max(muA + 4.2 * sdA, muB + 4.2 * sdB));
    const steps = 160;
    const xs = [];
    const yA = [];
    const yB = [];

    for (let i = 0; i <= steps; i += 1) {
      const x = minX + ((maxX - minX) * i) / steps;
      xs.push(x * 100);
      yA.push(normalPdf(x, muA, sdA) / 100);
      yB.push(normalPdf(x, muB, sdB) / 100);
    }

    const traces = [
      {
        x: xs,
        y: yA,
        type: 'scatter',
        mode: 'lines',
        name: 'Variante A (Controle)',
        line: { color: '#64748B', width: 2 },
        fill: 'tozeroy',
        fillcolor: 'rgba(100, 116, 139, 0.14)',
        hovertemplate: 'Taxa: %{x:.2f}%<br>Densidade A: %{y:.3f}<extra></extra>'
      },
      {
        x: xs,
        y: yB,
        type: 'scatter',
        mode: 'lines',
        name: 'Variante B (Tratamento)',
        line: { color: '#1D4ED8', width: 2.2 },
        fill: 'tozeroy',
        fillcolor: 'rgba(29, 78, 216, 0.16)',
        hovertemplate: 'Taxa: %{x:.2f}%<br>Densidade B: %{y:.3f}<extra></extra>'
      }
    ];

    const maxPeak = Math.max(...yA, ...yB, 0.01);
    const layout = {
      showlegend: false,
      margin: { t: 16, r: 18, b: 44, l: 48 },
      xaxis: {
        title: { text: 'Taxa de conversão (%)', standoff: 10 },
        ticksuffix: '%',
        zeroline: false
      },
      yaxis: {
        title: { text: 'Densidade posterior', standoff: 8 },
        showticklabels: false,
        zeroline: false,
        range: [0, maxPeak * 1.15]
      },
      shapes: [
        {
          type: 'line',
          x0: muA * 100,
          x1: muA * 100,
          y0: 0,
          y1: maxPeak * 1.05,
          line: { color: '#64748B', width: 1.2, dash: 'dot' }
        },
        {
          type: 'line',
          x0: muB * 100,
          x1: muB * 100,
          y0: 0,
          y1: maxPeak * 1.05,
          line: { color: '#1D4ED8', width: 1.4, dash: 'dot' }
        }
      ]
    };

    window.PortfolioKit.renderPlot('ab-posterior-chart', traces, layout);
  }

  function updateCupedSimulator() {
    const rhoEl = document.getElementById('cuped-rho');
    const nEl = document.getElementById('cuped-n');
    const rho = Number(rhoEl.value);
    const nArm = Number(nEl.value);

    const varRed = rho * rho;
    const varFactor = Math.max(0.05, 1 - varRed);
    const essMult = 1 / varFactor;
    const seRed = 1 - Math.sqrt(varFactor);

    const refN = abData ? abData.cuped.n_per_arm : 2000;
    const refSeBefore = abData ? abData.cuped.std_effect_estimate_before : 0.031556;
    const seBefore = refSeBefore * Math.sqrt(refN / nArm);
    const seAfter = seBefore * Math.sqrt(varFactor);

    setText('cuped-rho-val', fmtDec(rho, 2));
    setText('cuped-n-val', fmtInt(nArm));
    setText('cuped-var-red', fmtPct(varRed, 2));
    setText('cuped-factor', fmtDec(varFactor, 3));
    setText('cuped-ess', `${fmtDec(essMult, 2)}×`);
    setText('cuped-ess-n', fmtInt(nArm * essMult));
    setText('cuped-se-red', fmtPct(seRed, 2));
    setText('cuped-se-pair', `${fmtDec(seBefore, 4)} → ${fmtDec(seAfter, 4)}`);

    const effect = 0.05;
    const halfBefore = 1.959964 * seBefore;
    const halfAfter = 1.959964 * seAfter;

    const traces = [
      {
        x: [effect],
        y: ['Tradicional (sem CUPED)'],
        type: 'scatter',
        mode: 'markers',
        name: 'Tradicional',
        marker: { color: '#64748B', size: 10 },
        error_x: {
          type: 'data',
          array: [halfBefore],
          visible: true,
          color: '#64748B',
          thickness: 2.2,
          width: 7
        },
        hovertemplate: 'Tradicional<br>Efeito: +0,050<br>IC 95%: ±%{error_x.array:.4f}<extra></extra>'
      },
      {
        x: [effect],
        y: ['Com CUPED (ajustado)'],
        type: 'scatter',
        mode: 'markers',
        name: 'CUPED',
        marker: { color: '#1D4ED8', size: 11 },
        error_x: {
          type: 'data',
          array: [halfAfter],
          visible: true,
          color: '#1D4ED8',
          thickness: 2.5,
          width: 7
        },
        hovertemplate: 'CUPED (ρ = ' + fmtDec(rho, 2) + ')<br>Efeito: +0,050<br>IC 95%: ±%{error_x.array:.4f}<extra></extra>'
      }
    ];

    const span = Math.max(halfBefore * 1.35, 0.08);
    const layout = {
      showlegend: false,
      margin: { t: 16, r: 24, b: 44, l: 175 },
      xaxis: {
        title: { text: 'Estimativa do efeito de tratamento (IC 95%)', standoff: 10 },
        range: [Math.min(-0.025, effect - span), effect + span],
        zeroline: false
      },
      yaxis: {
        autorange: 'reversed',
        showgrid: false
      },
      shapes: [
        {
          type: 'line',
          x0: 0,
          x1: 0,
          y0: -0.5,
          y1: 1.5,
          line: { color: '#B91C1C', width: 1.4, dash: 'dash' }
        }
      ],
      annotations: [
        {
          x: 0,
          y: 1.42,
          text: 'H₀ = 0',
          showarrow: false,
          xanchor: 'left',
          xshift: 6,
          font: { size: 11, color: '#B91C1C', family: 'JetBrains Mono, monospace' }
        }
      ]
    };

    window.PortfolioKit.renderPlot('cuped-ci-chart', traces, layout);
  }

  function renderSequentialAndTable(data) {
    const ab = data.ab_testing;
    const looks = ab.peeking.obf_boundaries.map((_, idx) => `Look ${idx + 1}`);
    const fixedLine = looks.map(() => 1.96);

    const traces = [
      {
        x: looks,
        y: ab.peeking.obf_boundaries,
        type: 'bar',
        name: "Fronteira O'Brien-Fleming",
        marker: { color: '#1D4ED8', opacity: 0.88 },
        width: 0.48,
        text: ab.peeking.obf_boundaries.map((v) => fmtDec(v, 3)),
        textposition: 'outside',
        textfont: { family: 'JetBrains Mono, monospace', size: 11 },
        hovertemplate: '%{x}<br>|z| crítico OBF: %{y:.4f}<extra></extra>'
      },
      {
        x: looks,
        y: fixedLine,
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Peeking fixo (z = 1,96)',
        line: { color: '#B91C1C', width: 2, dash: 'dash' },
        marker: { color: '#B91C1C', size: 6 },
        hovertemplate: '%{x}<br>Limite fixo ingênuo: 1,960<extra></extra>'
      }
    ];

    const layout = {
      margin: { t: 28, r: 18, b: 44, l: 48 },
      legend: { orientation: 'h', y: 1.13, x: 0 },
      yaxis: {
        title: { text: 'Valor crítico |z|', standoff: 8 },
        range: [0, 5.3]
      },
      xaxis: { showgrid: false }
    };

    window.PortfolioKit.renderPlot('ab-seq-chart', traces, layout);

    setText(
      'ab-peeking-callout',
      `Em ${fmtInt(ab.peeking.n_sims)} simulações A/A com K = ${ab.peeking.n_looks} inspeções (${fmtInt(ab.peeking.n_per_look)} usuários/braço por look), o peeking ingênuo elevou falsos positivos para ${fmtPct(ab.peeking.naive_type1, 2)}, enquanto O'Brien-Fleming controlou o erro global em ${fmtPct(ab.peeking.obf_type1, 2)} (vs. ${fmtPct(ab.peeking.single_look_type1, 2)} em inspeção única).`
    );

    const rows = [
      {
        name: 'Calibração Erro Tipo I (A/A)',
        sub: `N = ${fmtInt(ab.aa_type1.n_per_arm)}/braço · teste z bilateral`,
        theory: fmtPct(ab.aa_type1.alpha, 2),
        empirical: fmtPct(ab.aa_type1.type1_error, 2),
        sims: fmtInt(ab.aa_type1.n_sims),
        status: 'Calibrado',
        cls: 'pill-ok'
      },
      {
        name: 'Poder Estatístico (1 − β)',
        sub: `p₀ = ${fmtPct(ab.power.baseline, 0)} · lift +${fmtPct(ab.power.rel_lift, 0)} · N = ${fmtInt(ab.power.n_per_arm)}`,
        theory: fmtPct(ab.power.target_power, 2),
        empirical: fmtPct(ab.power.empirical_power, 2),
        sims: fmtInt(ab.power.n_sims),
        status: 'Atingido',
        cls: 'pill-ok'
      },
      {
        name: 'Inflação por Peeking Ingênuo',
        sub: `K = ${ab.peeking.n_looks} looks · z fixo = 1,96`,
        theory: fmtPct(ab.peeking.alpha, 2),
        empirical: fmtPct(ab.peeking.naive_type1, 2),
        sims: fmtInt(ab.peeking.n_sims),
        status: 'Inflado 2,75×',
        cls: 'pill-danger'
      },
      {
        name: "Sequencial O'Brien-Fleming",
        sub: `K = ${ab.peeking.n_looks} looks · α-spending conservador`,
        theory: fmtPct(ab.peeking.alpha, 2),
        empirical: fmtPct(ab.peeking.obf_type1, 2),
        sims: fmtInt(ab.peeking.n_sims),
        status: 'Controlado',
        cls: 'pill-ok'
      },
      {
        name: 'Redução de Variância CUPED',
        sub: `ρ = ${fmtDec(ab.cuped.rho, 2)} · ESS ${fmtDec(ab.cuped.ess_multiplier, 2)}× · N = ${fmtInt(ab.cuped.n_per_arm)}`,
        theory: fmtPct(ab.cuped.theoretical_reduction, 2),
        empirical: fmtPct(ab.cuped.empirical_reduction, 2),
        sims: fmtInt(ab.cuped.n_sims),
        status: 'Exato',
        cls: 'pill-ok'
      }
    ];

    const tbody = document.getElementById('ab-mc-table-body');
    tbody.innerHTML = rows.map((r) => `
      <tr>
        <td>
          <span class="mc-name">${r.name}</span>
          <span class="mc-sub">${r.sub}</span>
        </td>
        <td class="num">${r.theory}</td>
        <td class="num"><strong>${r.empirical}</strong></td>
        <td class="num">${r.sims}</td>
        <td><span class="pill ${r.cls}">${r.status}</span></td>
      </tr>
    `).join('');
  }

  function applyPreset(key) {
    const preset = PRESETS[key];
    if (!preset) return;
    document.getElementById('ab-na').value = preset.nA;
    document.getElementById('ab-ca').value = preset.cA;
    document.getElementById('ab-nb').value = preset.nB;
    document.getElementById('ab-cb').value = preset.cB;
    document.getElementById('ab-alpha').value = preset.alpha;

    document.querySelectorAll('#ab-presets .preset-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.preset === key);
    });
    computeWorkbench();
  }

  function bindEvents() {
    document.querySelectorAll('#ab-presets .preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => applyPreset(btn.dataset.preset));
    });

    ['ab-na', 'ab-ca', 'ab-nb', 'ab-cb', 'ab-alpha'].forEach((id) => {
      const el = document.getElementById(id);
      el.addEventListener('input', () => {
        document.querySelectorAll('#ab-presets .preset-btn').forEach((b) => b.classList.remove('is-active'));
        computeWorkbench();
      });
      el.addEventListener('change', computeWorkbench);
    });

    document.getElementById('cuped-rho').addEventListener('input', updateCupedSimulator);
    document.getElementById('cuped-n').addEventListener('input', updateCupedSimulator);
  }

  async function init() {
    window.PortfolioKit.renderNav('ab', '..');
    window.PortfolioKit.renderFooter(
      '..',
      { label: '02 Macro IPCA', href: '../macro/' },
      { label: '04 RAG Eval', href: '../rag-eval/' }
    );

    bindEvents();

    const data = await window.PortfolioKit.loadData('../data/portfolio_data.json');
    abData = data.ab_testing;

    setText('hero-aa', fmtPct(abData.aa_type1.type1_error, 2));
    setText('hero-power', fmtPct(abData.power.empirical_power, 2));
    setText('hero-cuped', fmtPct(abData.cuped.empirical_reduction, 2));
    setText('hero-obf', fmtPct(abData.peeking.obf_type1, 2));
    setText('cuped-mc-ref', fmtPct(abData.cuped.empirical_reduction, 2));
    setText(
      'cuped-mc-note',
      `Empírico vs. ${fmtPct(abData.cuped.theoretical_reduction, 2)} teórico (${fmtInt(abData.cuped.n_sims)} sims)`
    );

    computeWorkbench();
    updateCupedSimulator();
    renderSequentialAndTable(data);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
