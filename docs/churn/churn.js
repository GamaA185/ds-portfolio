/* Page 01: Profit-Driven Churn Retention Workbench */
(function () {
  'use strict';

  const DATA_URL = '../data/portfolio_data.json';

  const FEATURE_LABELS = {
    is_month_to_month: 'Contrato mensal (Month-to-Month)',
    tenure: 'Tempo de casa (tenure)',
    'contract_Two year': 'Contrato bienal (Two year)',
    avg_historical_monthly: 'Fatura mensal média histórica',
    monthly_charges: 'Fatura mensal atual',
    monthly_charge_delta: 'Delta fatura atual vs. histórica',
    online_security_No: 'Sem segurança online',
    total_charges: 'Receita acumulada (TotalCharges)',
    'contract_Month-to-month': 'Dummy contrato mensal',
    has_fiber_no_support: 'Fibra óptica sem suporte técnico',
    is_electronic_check: 'Pagamento via Electronic Check',
    'internet_service_Fiber optic': 'Internet Fibra Óptica'
  };

  const FEATURE_LABELS_SHORT = {
    is_month_to_month: 'Contrato mensal',
    tenure: 'Tempo de casa',
    'contract_Two year': 'Contrato bienal',
    avg_historical_monthly: 'Fatura média hist.',
    monthly_charges: 'Fatura mensal',
    monthly_charge_delta: 'Delta da fatura',
    online_security_No: 'Sem seg. online',
    total_charges: 'Receita total',
    'contract_Month-to-month': 'Dummy mensal',
    has_fiber_no_support: 'Fibra sem suporte',
    is_electronic_check: 'Electronic Check',
    'internet_service_Fiber optic': 'Fibra óptica'
  };

  const state = {
    data: null,
    activeModel: 'logreg_baseline',
    params: {
      horizon: 12,
      margin: 70,
      gamma: 35,
      alpha: 50,
      discount: 20,
      offerMonths: 3,
      contactCost: 5,
      capacityPct: 100
    }
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function formatUsd(val) {
    const abs = Math.abs(val);
    const formatted = abs.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
    return val < 0 ? '-$' + formatted : '$' + formatted;
  }

  function formatSignedUsd(val) {
    const abs = Math.abs(val);
    const formatted = abs.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
    return val >= 0 ? '+$' + formatted : '-$' + formatted;
  }

  function formatInt(val) {
    return Math.round(val).toLocaleString('pt-BR');
  }

  function formatPct(val, digits) {
    const d = typeof digits === 'number' ? digits : 1;
    return val.toFixed(d).replace('.', ',') + '%';
  }

  function getProbs(testSet, modelKey) {
    return modelKey === 'lgbm_calibrated' ? testSet.prob_lgbm : testSet.prob_logreg;
  }

  function getModelDisplayName(modelKey) {
    return modelKey === 'lgbm_calibrated' ? 'LightGBM Calibrado' : 'Regressão Logística';
  }

  function evaluatePolicies(churnData, modelKey, params) {
    const testSet = churnData.test_set;
    const valSet = churnData.val_set;
    const n = testSet.n;
    const charges = testSet.monthly_charges;
    const probs = getProbs(testSet, modelKey);
    const yTrue = testSet.y_true;

    const horizon = params.horizon;
    const margin = params.margin / 100;
    const gamma = params.gamma / 100;
    const alpha = params.alpha / 100;
    const discount = params.discount / 100;
    const offerMonths = params.offerMonths;
    const contactCost = params.contactCost;
    const maxCap = Math.max(1, Math.floor((n * params.capacityPct) / 100));

    const customers = new Array(n);
    for (let i = 0; i < n; i++) {
      const charge = charges[i];
      const p = probs[i];
      const y = yTrue[i];
      const vRisk = charge * horizon * margin;
      const cOffer = charge * discount * offerMonths;
      const ev = p * gamma * (vRisk - cOffer) - (1 - p) * alpha * cOffer - contactCost;
      const realized =
        y === 1
          ? gamma * (vRisk - cOffer) - contactCost
          : -alpha * cOffer - contactCost;
      const cost =
        y === 1
          ? gamma * cOffer + contactCost
          : alpha * cOffer + contactCost;

      customers[i] = { p: p, ev: ev, realized: realized, cost: cost, y: y };
    }

    // 1. Expected Profit Policy: rank by EV desc, take ev > 0 up to maxCap
    const byEv = customers.slice().sort(function (a, b) {
      return b.ev - a.ev;
    });
    let evProfit = 0;
    let evCost = 0;
    let evCount = 0;
    let evHits = 0;
    for (let i = 0; i < byEv.length; i++) {
      if (byEv[i].ev > 0 && evCount < maxCap) {
        evProfit += byEv[i].realized;
        evCost += byEv[i].cost;
        evCount += 1;
        if (byEv[i].y === 1) evHits += 1;
      }
    }

    // 2. Naive Policy: p >= 0.50 (if over capacity, prioritize highest p)
    const byProb = customers.slice().sort(function (a, b) {
      return b.p - a.p;
    });
    let naiveProfit = 0;
    let naiveCost = 0;
    let naiveCount = 0;
    for (let i = 0; i < byProb.length; i++) {
      if (byProb[i].p >= 0.5 && naiveCount < maxCap) {
        naiveProfit += byProb[i].realized;
        naiveCost += byProb[i].cost;
        naiveCount += 1;
      }
    }

    // 3. Optimal Uniform Threshold Policy: tuned strictly on val_set (no test leakage),
    //    then evaluated out-of-sample on test_set subject to capacity.
    let bestUniformThreshold = 0.5;
    if (valSet && valSet.n > 0) {
      const valN = valSet.n;
      const valCharges = valSet.monthly_charges;
      const valProbs = getProbs(valSet, modelKey);
      const valY = valSet.y_true;
      const valMaxCap = Math.max(1, Math.floor((valN * params.capacityPct) / 100));
      const valCustomers = new Array(valN);
      for (let i = 0; i < valN; i++) {
        const charge = valCharges[i];
        const vRisk = charge * horizon * margin;
        const cOffer = charge * discount * offerMonths;
        const realized =
          valY[i] === 1
            ? gamma * (vRisk - cOffer) - contactCost
            : -alpha * cOffer - contactCost;
        valCustomers[i] = { p: valProbs[i], realized: realized };
      }
      const byValProb = valCustomers.sort(function (a, b) {
        return b.p - a.p;
      });
      let bestValProfit = -Infinity;
      for (let step = 1; step <= 99; step++) {
        const t = step / 100;
        let profit = 0;
        let count = 0;
        for (let i = 0; i < byValProb.length; i++) {
          if (byValProb[i].p >= t && count < valMaxCap) {
            profit += byValProb[i].realized;
            count += 1;
          } else if (byValProb[i].p < t) {
            break;
          }
        }
        if (profit > bestValProfit) {
          bestValProfit = profit;
          bestUniformThreshold = t;
        }
      }
    } else if (
      churnData.models &&
      churnData.models[modelKey] &&
      churnData.models[modelKey].policies &&
      churnData.models[modelKey].policies.optimal_uniform_threshold
    ) {
      bestUniformThreshold =
        churnData.models[modelKey].policies.optimal_uniform_threshold.threshold;
    }

    let bestUniformProfit = 0;
    let bestUniformCount = 0;
    for (let i = 0; i < byProb.length; i++) {
      if (byProb[i].p >= bestUniformThreshold && bestUniformCount < maxCap) {
        bestUniformProfit += byProb[i].realized;
        bestUniformCount += 1;
      } else if (byProb[i].p < bestUniformThreshold) {
        break;
      }
    }

    // 4. Cumulative Profit Curves (sampled every ~1% for crisp rendering)
    const pctAxis = [0];
    const cumEvCurve = [0];
    const cumProbCurve = [0];
    let runEv = 0;
    let runProb = 0;
    let evPositiveCutoffPct = 0;
    let foundPositiveCutoff = false;

    for (let i = 0; i < n; i++) {
      runEv += byEv[i].realized;
      runProb += byProb[i].realized;
      if (!foundPositiveCutoff && byEv[i].ev <= 0) {
        evPositiveCutoffPct = (i / n) * 100;
        foundPositiveCutoff = true;
      }
      if ((i + 1) % 10 === 0 || i === n - 1) {
        pctAxis.push(((i + 1) / n) * 100);
        cumEvCurve.push(Number(runEv.toFixed(2)));
        cumProbCurve.push(Number(runProb.toFixed(2)));
      }
    }
    if (!foundPositiveCutoff) {
      evPositiveCutoffPct = 100;
    }

    const roiPct = evCost > 0 ? (evProfit / evCost) * 100 : 0;

    return {
      n: n,
      maxCap: maxCap,
      ev: {
        profit: evProfit,
        cost: evCost,
        roiPct: roiPct,
        count: evCount,
        ratePct: (evCount / n) * 100,
        precisionPct: evCount > 0 ? (evHits / evCount) * 100 : 0
      },
      naive: {
        profit: naiveProfit,
        cost: naiveCost,
        count: naiveCount
      },
      uniform: {
        profit: bestUniformProfit,
        threshold: bestUniformThreshold,
        count: bestUniformCount
      },
      gainVsNaive: evProfit - naiveProfit,
      curves: {
        pctAxis: pctAxis,
        cumEvCurve: cumEvCurve,
        cumProbCurve: cumProbCurve,
        evCutoffPct: Math.min(evPositiveCutoffPct, params.capacityPct),
        capacityPct: params.capacityPct
      }
    };
  }

  function updateReadouts() {
    const p = state.params;
    const n = state.data ? state.data.churn.test_set.n : 1409;
    const maxCap = Math.max(1, Math.floor((n * p.capacityPct) / 100));

    byId('val-horizon').textContent = p.horizon + ' m';
    byId('val-margin').textContent = p.margin + '%';
    byId('val-gamma').textContent = p.gamma + '%';
    byId('val-alpha').textContent = p.alpha + '%';
    byId('val-discount').textContent = p.discount + '%';
    byId('val-offer-months').textContent = p.offerMonths + ' m';
    byId('val-contact').textContent = '$' + p.contactCost;
    byId('val-capacity').textContent = p.capacityPct + '%';
    byId('capacity-note').textContent =
      'Limite operacional: ' + formatInt(maxCap) + ' de ' + formatInt(n) + ' clientes';
  }

  function updateWorkbench() {
    if (!state.data) return;
    const result = evaluatePolicies(state.data.churn, state.activeModel, state.params);

    // Update KPI strip
    const evEl = byId('kpi-ev-profit');
    evEl.textContent = formatUsd(result.ev.profit);
    evEl.className = 'kpi-val ' + (result.ev.profit >= 0 ? 'is-positive' : 'is-accent');
    byId('kpi-ev-sub').textContent = 'Custo realizado: ' + formatUsd(result.ev.cost);

    const gainEl = byId('kpi-gain');
    gainEl.textContent = formatSignedUsd(result.gainVsNaive);
    gainEl.className = 'kpi-val ' + (result.gainVsNaive >= 0 ? 'is-positive' : 'is-accent');
    byId('kpi-gain-sub').textContent = 'Corte 0,50 gera ' + formatUsd(result.naive.profit);

    byId('kpi-targeted').textContent = formatInt(result.ev.count);
    byId('kpi-targeted-sub').textContent =
      formatPct(result.ev.ratePct, 1) + ' da base · Precisão ' + formatPct(result.ev.precisionPct, 1);

    const roiEl = byId('kpi-roi');
    roiEl.textContent = formatPct(result.ev.roiPct, 1);
    roiEl.className = 'kpi-val ' + (result.ev.roiPct >= 0 ? 'is-positive' : 'is-accent');
    byId('kpi-roi-sub').textContent = 'Retorno sobre desembolso efetivo';

    byId('badge-active-model').textContent = getModelDisplayName(state.activeModel);

    renderPoliciesChart(result);
    renderCumulativeChart(result);
  }

  function renderPoliciesChart(result) {
    const isNarrow = window.innerWidth < 540;
    const labels = isNarrow
      ? ['Corte<br>0,50', 'Threshold<br>Ótimo', 'E[Π] > 0']
      : [
          'Corte Ingênuo<br>(p ≥ 0,50)',
          'Threshold Ótimo<br>(p ≥ ' + result.uniform.threshold.toFixed(2).replace('.', ',') + ')',
          'Lucro Esperado<br>(E[Π] > 0)'
        ];
    const values = [
      Number(result.naive.profit.toFixed(2)),
      Number(result.uniform.profit.toFixed(2)),
      Number(result.ev.profit.toFixed(2))
    ];
    const colors = ['#9BAAB9', '#5B7C6B', '#0F5132'];
    const counts = [result.naive.count, result.uniform.count, result.ev.count];

    const trace = {
      type: 'bar',
      x: labels,
      y: values,
      marker: {
        color: colors,
        line: { width: 0 }
      },
      text: values.map(function (v) {
        return formatUsd(v);
      }),
      textposition: 'outside',
      textfont: {
        family: 'IBM Plex Sans, sans-serif',
        size: isNarrow ? 11 : 12,
        color: '#111820'
      },
      customdata: counts,
      hovertemplate:
        '<b>%{x}</b><br>Lucro realizado: %{text}<br>Clientes acionados: %{customdata}<extra></extra>'
    };

    const maxVal = Math.max.apply(null, values.concat([1000]));
    const minVal = Math.min.apply(null, values.concat([0]));
    const padTop = Math.max(maxVal * 0.2, 2800);
    const padBottom = minVal < 0 ? minVal * 1.18 : 0;

    window.PortfolioKit.renderPlot('chart-policies', [trace], {
      margin: isNarrow
        ? { t: 26, r: 12, b: 48, l: 54 }
        : { t: 28, r: 20, b: 50, l: 68 },
      yaxis: {
        title: { text: isNarrow ? 'Lucro ($)' : 'Lucro líquido realizado ($)', font: { size: 11 } },
        tickprefix: '$',
        range: [padBottom, maxVal + padTop],
        zeroline: true,
        zerolinecolor: '#C7D1DC'
      },
      xaxis: {
        showgrid: false,
        tickangle: 0
      },
      showlegend: false,
      bargap: 0.42
    });
  }

  function renderCumulativeChart(result) {
    const isNarrow = window.innerWidth < 540;
    const c = result.curves;
    const traces = [
      {
        type: 'scatter',
        mode: 'lines',
        name: isNarrow ? 'E[Lucro]' : 'Ranking por E[Lucro]',
        x: c.pctAxis,
        y: c.cumEvCurve,
        line: { color: '#0F5132', width: 2.6 },
        hovertemplate: 'Top %{x:.1f}% da base<br>Lucro (E[Lucro]): $%{y:,.2f}<extra></extra>'
      },
      {
        type: 'scatter',
        mode: 'lines',
        name: isNarrow ? 'P(Churn)' : 'Ranking por P(Churn)',
        x: c.pctAxis,
        y: c.cumProbCurve,
        line: { color: '#6B7280', width: 2, dash: 'dash' },
        hovertemplate: 'Top %{x:.1f}% da base<br>Lucro (P(Churn)): $%{y:,.2f}<extra></extra>'
      }
    ];

    const shapes = [
      {
        type: 'line',
        x0: c.evCutoffPct,
        x1: c.evCutoffPct,
        y0: 0,
        y1: 1,
        yref: 'paper',
        line: { color: '#B91C1C', width: 1.4, dash: 'dot' }
      }
    ];

    const anchorRight = isNarrow ? c.evCutoffPct > 42 : c.evCutoffPct > 72;
    const annotations = [
      {
        x: c.evCutoffPct,
        y: isNarrow ? 0.94 : 0.97,
        yref: 'paper',
        text: (isNarrow ? 'E[Π]>0 (' : 'Corte E[Π]>0 (') + c.evCutoffPct.toFixed(1).replace('.', ',') + '%)',
        showarrow: false,
        xanchor: anchorRight ? 'right' : 'left',
        xshift: anchorRight ? -6 : 6,
        font: {
          family: 'IBM Plex Sans, sans-serif',
          size: isNarrow ? 10 : 11,
          color: '#B91C1C'
        },
        bgcolor: 'rgba(255,255,255,0.9)',
        borderpad: 3
      }
    ];

    window.PortfolioKit.renderPlot('chart-cumulative', traces, {
      margin: isNarrow
        ? { t: 46, r: 12, b: 44, l: 54 }
        : { t: 32, r: 20, b: 48, l: 68 },
      xaxis: {
        title: {
          text: isNarrow ? '% da base acionada' : '% da base de clientes acionada (ordenada por prioridade)',
          font: { size: 11 }
        },
        ticksuffix: '%',
        range: [0, 100]
      },
      yaxis: {
        title: { text: isNarrow ? 'Lucro acum. ($)' : 'Lucro acumulado realizado ($)', font: { size: 11 } },
        tickprefix: '$',
        zeroline: true,
        zerolinecolor: '#C7D1DC'
      },
      legend: {
        orientation: 'h',
        y: isNarrow ? 1.2 : 1.14,
        x: 0,
        font: { size: isNarrow ? 10 : 11 }
      },
      shapes: shapes,
      annotations: annotations
    });
  }

  function renderShapChart(shapItems) {
    const isNarrow = window.innerWidth < 540;
    const ordered = shapItems.slice().reverse();
    const labelMap = isNarrow ? FEATURE_LABELS_SHORT : FEATURE_LABELS;
    const labels = ordered.map(function (item) {
      return labelMap[item.feature] || item.feature;
    });
    const values = ordered.map(function (item) {
      return item.mean_abs_shap;
    });

    const trace = {
      type: 'bar',
      orientation: 'h',
      y: labels,
      x: values,
      marker: {
        color: values.map(function (_, idx) {
          return idx >= values.length - 3 ? '#0F5132' : '#4C7C65';
        })
      },
      text: values.map(function (v) {
        return v.toFixed(3);
      }),
      textposition: 'outside',
      cliponaxis: false,
      textfont: {
        family: 'IBM Plex Sans, sans-serif',
        size: isNarrow ? 10 : 11,
        color: '#111820'
      },
      hovertemplate: '<b>%{y}</b><br>Mean |SHAP|: %{x:.4f}<extra></extra>'
    };

    const maxX = Math.max.apply(null, values);
    window.PortfolioKit.renderPlot('chart-shap', [trace], {
      margin: isNarrow
        ? { t: 12, r: 44, b: 42, l: 118 }
        : { t: 16, r: 52, b: 44, l: 205 },
      xaxis: {
        title: {
          text: isNarrow ? '|SHAP| médio' : 'Importância média absoluta (|SHAP|)',
          font: { size: 11 }
        },
        range: [0, maxX * (isNarrow ? 1.28 : 1.18)]
      },
      yaxis: {
        showgrid: false,
        ticksuffix: '  ',
        tickfont: { size: isNarrow ? 10 : 11, family: 'IBM Plex Sans, sans-serif' }
      },
      showlegend: false,
      bargap: 0.28
    });
  }

  function renderCalibrationChart(calibBins) {
    const logregBins = calibBins['Logistic Regression (Baseline)'] || [];
    const lgbmBins = calibBins['LightGBM Calibrado'] || [];

    const traces = [
      {
        type: 'scatter',
        mode: 'lines',
        name: 'Calibração perfeita',
        x: [0, 1],
        y: [0, 1],
        line: { color: '#9CA3AF', width: 1.4, dash: 'dot' },
        hoverinfo: 'skip'
      },
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Regressão Logística',
        x: logregBins.map(function (b) { return b.mean_predicted_prob; }),
        y: logregBins.map(function (b) { return b.fraction_of_positives; }),
        line: { color: '#0F5132', width: 2.3 },
        marker: { size: 7, color: '#0F5132' },
        hovertemplate: 'LogReg<br>Previsto: %{x:.3f}<br>Observado: %{y:.3f}<extra></extra>'
      },
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: 'LightGBM Calibrado',
        x: lgbmBins.map(function (b) { return b.mean_predicted_prob; }),
        y: lgbmBins.map(function (b) { return b.fraction_of_positives; }),
        line: { color: '#B91C1C', width: 2.2 },
        marker: { size: 7, symbol: 'diamond', color: '#B91C1C' },
        hovertemplate: 'LightGBM<br>Previsto: %{x:.3f}<br>Observado: %{y:.3f}<extra></extra>'
      }
    ];

    window.PortfolioKit.renderPlot('chart-calibration', traces, {
      margin: { t: 24, r: 20, b: 48, l: 58 },
      xaxis: {
        title: { text: 'Probabilidade média prevista', font: { size: 11 } },
        range: [0, 0.85]
      },
      yaxis: {
        title: { text: 'Fração observada de churn', font: { size: 11 } },
        range: [0, 0.85]
      },
      legend: {
        orientation: 'h',
        y: 1.12,
        x: 0,
        font: { size: 11 }
      }
    });
  }

  function renderMetricsTable(models) {
    const rows = [
      {
        key: 'logreg_baseline',
        name: 'Regressão Logística (Baseline)',
        sub: 'Pipeline linear regularizado L2 · calibração natural'
      },
      {
        key: 'lgbm_calibrated',
        name: 'LightGBM Calibrado',
        sub: 'Gradient boosting + calibração sigmoide (CV=5 no treino)'
      }
    ];

    const html = rows
      .map(function (row) {
        const m = models[row.key];
        const c = m.classification;
        const p = m.policies;
        return (
          '<tr>' +
          '<td><span class="model-cell-name">' + row.name + '</span><span class="model-cell-sub">' + row.sub + '</span></td>' +
          '<td class="num">' + c.roc_auc.toFixed(4) + '</td>' +
          '<td class="num col-minor">' + c.pr_auc.toFixed(4) + '</td>' +
          '<td class="num col-minor">' + c.brier_score.toFixed(4) + '</td>' +
          '<td class="num col-minor">' + c.log_loss.toFixed(4) + '</td>' +
          '<td class="num val-accent">' + formatUsd(p.expected_profit_policy.realized_profit) + '</td>' +
          '<td class="num val-accent col-minor">' + formatSignedUsd(p.incremental_profit_vs_naive) + '</td>' +
          '</tr>'
        );
      })
      .join('');

    byId('tbody-model-metrics').innerHTML = html;
  }

  function bindControls() {
    const sliderMap = [
      ['sl-horizon', 'horizon'],
      ['sl-margin', 'margin'],
      ['sl-gamma', 'gamma'],
      ['sl-alpha', 'alpha'],
      ['sl-discount', 'discount'],
      ['sl-offer-months', 'offerMonths'],
      ['sl-contact', 'contactCost'],
      ['sl-capacity', 'capacityPct']
    ];

    sliderMap.forEach(function (pair) {
      const el = byId(pair[0]);
      const key = pair[1];
      el.addEventListener('input', function () {
        state.params[key] = Number(el.value);
        updateReadouts();
        updateWorkbench();
      });
    });

    const modelButtons = [byId('btn-model-logreg'), byId('btn-model-lgbm')];
    modelButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.activeModel = btn.getAttribute('data-model');
        modelButtons.forEach(function (other) {
          other.classList.toggle('is-active', other === btn);
        });
        updateWorkbench();
      });
    });

    byId('btn-reset').addEventListener('click', function () {
      const def = state.data.churn.economics_defaults;
      state.params = {
        horizon: def.horizon_months,
        margin: Math.round(def.gross_margin * 100),
        gamma: Math.round(def.save_rate * 100),
        alpha: Math.round(def.loyal_take_rate * 100),
        discount: Math.round(def.offer_discount_pct * 100),
        offerMonths: def.offer_months,
        contactCost: def.contact_cost,
        capacityPct: 100
      };

      byId('sl-horizon').value = state.params.horizon;
      byId('sl-margin').value = state.params.margin;
      byId('sl-gamma').value = state.params.gamma;
      byId('sl-alpha').value = state.params.alpha;
      byId('sl-discount').value = state.params.discount;
      byId('sl-offer-months').value = state.params.offerMonths;
      byId('sl-contact').value = state.params.contactCost;
      byId('sl-capacity').value = state.params.capacityPct;

      updateReadouts();
      updateWorkbench();
    });
  }

  async function init() {
    window.PortfolioKit.renderNav('churn', '..');
    window.PortfolioKit.renderFooter('..', null, {
      label: 'Monitor Macro & IPCA',
      href: '../macro/'
    });

    try {
      const data = await window.PortfolioKit.loadData(DATA_URL);
      state.data = data;

      const def = data.churn.economics_defaults;
      state.params = {
        horizon: def.horizon_months,
        margin: Math.round(def.gross_margin * 100),
        gamma: Math.round(def.save_rate * 100),
        alpha: Math.round(def.loyal_take_rate * 100),
        discount: Math.round(def.offer_discount_pct * 100),
        offerMonths: def.offer_months,
        contactCost: def.contact_cost,
        capacityPct: 100
      };

      bindControls();
      updateReadouts();
      updateWorkbench();
      renderShapChart(data.churn.shap_top12);
      renderCalibrationChart(data.churn.calibration_bins);
      renderMetricsTable(data.churn.models);

      let resizeTimer = null;
      window.addEventListener('resize', function () {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
          if (!state.data) return;
          updateWorkbench();
          renderShapChart(state.data.churn.shap_top12);
          renderCalibrationChart(state.data.churn.calibration_bins);
        }, 200);
      });
    } catch (err) {
      byId('tbody-model-metrics').innerHTML =
        '<tr><td colspan="7" class="table-loading">Erro ao carregar dados: ' +
        String(err && err.message ? err.message : err) +
        '</td></tr>';
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();

