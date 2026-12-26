/* Page 02: Central Bank / Financial Times IPCA Nowcast Bulletin */
(function () {
  'use strict';

  const DATA_URL = '../data/portfolio_data.json';

  const MODEL_META = {
    seasonal_lag12: {
      label: 'Sazonal t-12',
      predKey: 'pred_seasonal_lag12',
      color: '#111820',
      dash: 'solid',
      width: 2.1,
      tag: 'Campeão MAE',
      tagClass: 'tag-champion'
    },
    ridge: {
      label: 'RidgeCV',
      predKey: 'pred_ridge',
      color: '#0F5132',
      dash: 'solid',
      width: 2.0,
      tag: '-45% Largura',
      tagClass: 'tag-sharp'
    },
    lightgbm: {
      label: 'LightGBM',
      predKey: 'pred_lightgbm',
      color: '#9A5B13',
      dash: 'dot',
      width: 1.8,
      tag: null,
      tagClass: ''
    },
    persistence_lag1: {
      label: 'Persistência t-1',
      predKey: 'pred_persistence_lag1',
      color: '#7A8794',
      dash: 'dash',
      width: 1.6,
      tag: null,
      tagClass: ''
    }
  };

  const state = {
    macro: null,
    visibleModels: {
      seasonal_lag12: true,
      ridge: true,
      lightgbm: false,
      persistence_lag1: false
    },
    bandLevel: '80', // '80' | '90' | 'none'
    bandModel: 'ridge' // 'ridge' | 'seasonal_lag12'
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function fmtNumBr(val, digits) {
    const d = typeof digits === 'number' ? digits : 2;
    return Number(val).toFixed(d).replace('.', ',');
  }

  function fmtSignedPp(val, digits) {
    const d = typeof digits === 'number' ? digits : 2;
    const prefix = val > 0 ? '+' : '';
    return prefix + fmtNumBr(val, d) + ' p.p.';
  }

  function hydrateBulletin(latest) {
    byId('fc-observed-ref').textContent =
      'Último observado: ' + fmtNumBr(latest.last_observed_ipca_pct, 2) + '%';

    byId('fc-point').textContent = fmtNumBr(latest.point_forecast_pct, 2) + '%';
    byId('fc-delta').textContent = fmtSignedPp(latest.delta_vs_last_month_pp, 2);

    byId('fc-band-80').textContent =
      fmtNumBr(latest.conformal_80.lower_pct, 2) +
      '% a ' +
      fmtNumBr(latest.conformal_80.upper_pct, 2) +
      '%';
    byId('fc-band-80-hw').textContent =
      'Meia-largura ' + fmtNumBr(latest.conformal_80.half_width_pp, 2) + ' p.p.';

    byId('fc-band-90').textContent =
      fmtNumBr(latest.conformal_90.lower_pct, 2) +
      '% a ' +
      fmtNumBr(latest.conformal_90.upper_pct, 2) +
      '%';
    byId('fc-band-90-hw').textContent =
      'Meia-largura ' + fmtNumBr(latest.conformal_90.half_width_pp, 2) + ' p.p.';

    const champMeta = MODEL_META[latest.champion_model];
    byId('fc-champion').textContent = champMeta ? champMeta.label : latest.champion_display_name;
  }

  function renderFanChart() {
    if (!state.macro) return;
    const isNarrow = window.innerWidth < 540;
    const series = state.macro.backtest_series;
    const dates = series.map(function (r) { return r.ref_date + '-01'; });
    const realized = series.map(function (r) { return r.target_ipca; });
    const traces = [];

    // 1. Conformal Band Ribbon (drawn first so lines sit crisply on top)
    if (state.bandLevel !== 'none') {
      const bm = state.bandModel;
      const lvl = state.bandLevel;
      const lowerKey = 'lower' + lvl + '_' + bm;
      const upperKey = 'upper' + lvl + '_' + bm;
      const lowerVals = series.map(function (r) { return r[lowerKey]; });
      const upperVals = series.map(function (r) { return r[upperKey]; });

      const fillColor =
        bm === 'ridge' ? 'rgba(15, 81, 50, 0.13)' : 'rgba(17, 24, 32, 0.10)';
      const edgeColor =
        bm === 'ridge' ? 'rgba(15, 81, 50, 0.35)' : 'rgba(17, 24, 32, 0.30)';
      const bandTitle = isNarrow
        ? 'Banda ' + lvl + '% (' + MODEL_META[bm].label + ')'
        : 'Banda Conformal ' + lvl + '% (' + MODEL_META[bm].label + ')';

      traces.push({
        type: 'scatter',
        mode: 'lines',
        name: bandTitle + ' — Sup.',
        x: dates,
        y: upperVals,
        line: { color: edgeColor, width: 1, dash: 'dot' },
        showlegend: false,
        hovertemplate: '%{x|%m/%Y}<br>Limite superior ' + lvl + '%: %{y:.2f}%<extra></extra>'
      });

      traces.push({
        type: 'scatter',
        mode: 'lines',
        name: bandTitle,
        x: dates,
        y: lowerVals,
        fill: 'tonexty',
        fillcolor: fillColor,
        line: { color: edgeColor, width: 1, dash: 'dot' },
        hovertemplate: '%{x|%m/%Y}<br>Limite inferior ' + lvl + '%: %{y:.2f}%<extra></extra>'
      });
    }

    // 2. Selected Forecast Model Lines
    const modelOrder = ['seasonal_lag12', 'ridge', 'lightgbm', 'persistence_lag1'];
    modelOrder.forEach(function (key) {
      if (!state.visibleModels[key]) return;
      const meta = MODEL_META[key];
      traces.push({
        type: 'scatter',
        mode: 'lines',
        name: meta.label,
        x: dates,
        y: series.map(function (r) { return r[meta.predKey]; }),
        line: { color: meta.color, width: meta.width, dash: meta.dash },
        hovertemplate: meta.label + ' (%{x|%m/%Y}): %{y:.2f}%<extra></extra>'
      });
    });

    // 3. Realized IPCA (bold accent foreground line)
    traces.push({
      type: 'scatter',
      mode: 'lines+markers',
      name: isNarrow ? 'IPCA Real.' : 'IPCA Realizado (%)',
      x: dates,
      y: realized,
      line: { color: '#B91C1C', width: 2.6 },
      marker: { size: 4.5, color: '#B91C1C' },
      hovertemplate: '<b>IPCA Realizado (%{x|%m/%Y})</b>: %{y:.2f}%<extra></extra>'
    });

    window.PortfolioKit.renderPlot('chart-fanchart', traces, {
      margin: isNarrow
        ? { t: 74, r: 12, b: 42, l: 44 }
        : { t: 38, r: 18, b: 40, l: 58 },
      hovermode: 'x unified',
      xaxis: {
        type: 'date',
        tickformat: '%m/%y',
        dtick: isNarrow ? 'M6' : 'M3',
        tickangle: 0,
        range: ['2023-11-15', '2026-11-15'],
        showgrid: false
      },
      yaxis: {
        title: { text: isNarrow ? 'IPCA (%)' : 'IPCA mensal (%)', font: { size: 11 } },
        ticksuffix: '%',
        zeroline: true,
        zerolinecolor: '#9BAAB9',
        zerolinewidth: 1.2
      },
      legend: {
        orientation: 'h',
        y: isNarrow ? 1.32 : 1.15,
        yanchor: 'top',
        x: 0,
        font: { size: isNarrow ? 10 : 11 }
      }
    });

    updateFanChartCaption();
  }

  function updateFanChartCaption() {
    const el = byId('fanchart-caption');
    if (state.bandLevel === 'none') {
      el.textContent =
        'Bandas conformais ocultas. Exibindo apenas séries pontuais walk-forward contra o IPCA mensal realizado.';
      return;
    }

    const models = state.macro.models;
    const bm = state.bandModel;
    const m = models[bm];
    const is80 = state.bandLevel === '80';
    const cov = (is80 ? m.coverage_80 : m.coverage_90) * 100;
    const width = is80 ? m.avg_width_80 : m.avg_width_90;

    let extra = '';
    if (bm === 'ridge') {
      const seasWidth = is80
        ? models.seasonal_lag12.avg_width_80
        : models.seasonal_lag12.avg_width_90;
      const reductionPct = ((1 - width / seasWidth) * 100).toFixed(1).replace('.', ',');
      extra = ' (' + reductionPct + '% mais estreita que Sazonal t-12).';
    } else {
      extra = ' (banda mais ampla pela maior dispersão dos resíduos sazonais).';
    }

    el.textContent =
      'Banda conformal ' +
      state.bandLevel +
      '% do ' +
      MODEL_META[bm].label +
      ': cobertura empírica de ' +
      fmtNumBr(cov, 1) +
      '% com largura média de ' +
      fmtNumBr(width, 2) +
      ' p.p.' +
      extra;
  }

  function renderLeaderboard(models) {
    const order = ['seasonal_lag12', 'ridge', 'lightgbm', 'persistence_lag1'];
    const bestMae = Math.min.apply(
      null,
      order.map(function (k) { return models[k].mae; })
    );
    const bestWidth = Math.min.apply(
      null,
      order.map(function (k) { return models[k].avg_width_80; })
    );

    const html = order
      .map(function (key) {
        const m = models[key];
        const meta = MODEL_META[key];
        const badge = meta.tag ? '<span class="model-sub">' + meta.tag + '</span>' : '';
        const maeCls = m.mae === bestMae ? 'num val-best' : 'num';
        const widthCls = m.avg_width_80 === bestWidth ? 'num val-best' : 'num';

        return (
          '<tr>' +
          '<td><span class="model-name">' + meta.label + '</span>' + badge + '</td>' +
          '<td class="' + maeCls + '">' + fmtNumBr(m.mae, 4) + '</td>' +
          '<td class="num col-minor">' + fmtNumBr(m.rmse, 4) + '</td>' +
          '<td class="num">' + fmtNumBr(m.directional_accuracy * 100, 1) + '%</td>' +
          '<td class="num col-minor">' + fmtNumBr(m.coverage_80 * 100, 1) + '%</td>' +
          '<td class="' + widthCls + ' col-minor">' + fmtNumBr(m.avg_width_80, 4) + '</td>' +
          '</tr>'
        );
      })
      .join('');

    byId('tbody-macro-leaderboard').innerHTML = html;
  }

  function renderTradeoffChart(models) {
    const isNarrow = window.innerWidth < 540;
    const order = ['seasonal_lag12', 'ridge', 'lightgbm', 'persistence_lag1'];
    const xVals = order.map(function (k) { return models[k].mae; });
    const yVals = order.map(function (k) { return models[k].avg_width_80; });
    const labels = order.map(function (k) {
      if (isNarrow && k === 'persistence_lag1') return 'Persist. t-1';
      return MODEL_META[k].label;
    });
    const colors = order.map(function (k) { return MODEL_META[k].color; });
    const covs = order.map(function (k) { return (models[k].coverage_80 * 100).toFixed(1) + '%'; });

    const textPos = ['top right', 'bottom center', 'bottom right', 'top center'];

    const trace = {
      type: 'scatter',
      mode: 'markers+text',
      x: xVals,
      y: yVals,
      text: labels,
      textposition: textPos,
      textfont: {
        family: 'IBM Plex Sans, sans-serif',
        size: isNarrow ? 10 : 11,
        color: '#111820'
      },
      marker: {
        size: [13, 15, 11, 11],
        color: colors,
        line: { color: '#FFFFFF', width: 2 }
      },
      customdata: covs,
      hovertemplate:
        '<b>%{text}</b><br>MAE: %{x:.4f} p.p.<br>Largura 80%: %{y:.4f} p.p.<br>Cobertura 80%: %{customdata}<extra></extra>'
    };

    const ridgeM = models.ridge;
    const seasM = models.seasonal_lag12;
    const reductionPct = ((1 - ridgeM.avg_width_80 / seasM.avg_width_80) * 100).toFixed(0);

    window.PortfolioKit.renderPlot('chart-tradeoff', [trace], {
      margin: isNarrow
        ? { t: 20, r: 16, b: 46, l: 50 }
        : { t: 24, r: 24, b: 50, l: 60 },
      xaxis: {
        title: { text: isNarrow ? 'MAE (p.p.)' : 'Erro Médio Absoluto — MAE (p.p.)', font: { size: 11 } },
        range: [0.185, 0.355]
      },
      yaxis: {
        title: { text: isNarrow ? 'Largura 80% (p.p.)' : 'Largura média da banda 80% (p.p.)', font: { size: 11 } },
        range: [0.52, 1.48]
      },
      showlegend: false,
      annotations: [
        {
          x: ridgeM.mae,
          y: ridgeM.avg_width_80,
          ax: isNarrow ? 22 : 32,
          ay: isNarrow ? -84 : -96,
          text: 'RidgeCV: -' + reductionPct + '% largura<br>vs. Sazonal t-12',
          showarrow: true,
          arrowhead: 2,
          arrowsize: 0.9,
          arrowcolor: '#0F5132',
          font: {
            family: 'IBM Plex Sans, sans-serif',
            size: isNarrow ? 9.5 : 10.5,
            color: '#0F5132'
          },
          bgcolor: 'rgba(255,255,255,0.94)',
          bordercolor: '#0F5132',
          borderwidth: 1,
          borderpad: 4
        }
      ]
    });
  }

  function bindControls() {
    const checkMap = [
      ['chk-seasonal', 'seasonal_lag12'],
      ['chk-ridge', 'ridge'],
      ['chk-lgbm', 'lightgbm'],
      ['chk-persistence', 'persistence_lag1']
    ];

    checkMap.forEach(function (pair) {
      const el = byId(pair[0]);
      const key = pair[1];
      el.addEventListener('change', function () {
        state.visibleModels[key] = el.checked;
        renderFanChart();
      });
    });

    const bandButtons = [byId('btn-band-80'), byId('btn-band-90'), byId('btn-band-none')];
    bandButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.bandLevel = btn.getAttribute('data-band');
        bandButtons.forEach(function (other) {
          other.classList.toggle('is-active', other === btn);
        });
        renderFanChart();
      });
    });

    const bandModelButtons = [byId('btn-band-ridge'), byId('btn-band-seasonal')];
    bandModelButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.bandModel = btn.getAttribute('data-band-model');
        bandModelButtons.forEach(function (other) {
          other.classList.toggle('is-active', other === btn);
        });
        renderFanChart();
      });
    });
  }

  async function init() {
    window.PortfolioKit.renderNav('macro', '..');
    window.PortfolioKit.renderFooter(
      '..',
      { label: 'Churn e Lucro Esperado', href: '../churn/' },
      { label: 'A/B Testing e CUPED', href: '../ab-testing/' }
    );

    try {
      const data = await window.PortfolioKit.loadData(DATA_URL);
      state.macro = data.macro;

      hydrateBulletin(data.macro.latest_forecast);
      bindControls();
      renderFanChart();
      renderLeaderboard(data.macro.models);
      renderTradeoffChart(data.macro.models);

      let resizeTimer = null;
      window.addEventListener('resize', function () {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
          if (!state.macro) return;
          renderFanChart();
          renderTradeoffChart(state.macro.models);
        }, 200);
      });
    } catch (err) {
      byId('tbody-macro-leaderboard').innerHTML =
        '<tr><td colspan="6" class="table-loading">Erro ao carregar dados: ' +
        String(err && err.message ? err.message : err) +
        '</td></tr>';
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
