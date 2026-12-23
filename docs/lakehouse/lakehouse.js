/* Page 05 — Local Medallion Lakehouse Systems Console */
(function () {
  'use strict';

  const COLORS = {
    ink: '#ECEAE4',
    muted: '#949DA8',
    border: '#272C33',
    surface: '#181B1F',
    success: '#34D399',
    warn: '#E5A93B',
    polars: '#38BDF8',
    duckdb: '#F5C451',
    sand: '#D6CFC2',
  };

  const REASON_LABELS = {
    non_positive_distance: 'non_positive_distance',
    non_positive_fare: 'non_positive_fare',
    invalid_trip_duration: 'invalid_trip_duration',
    unknown_or_null_zone: 'unknown_or_null_zone',
    out_of_month_pickup: 'out_of_month_pickup',
  };

  const CONTRACT_LABELS = {
    completeness: 'Completude',
    uniqueness: 'Unicidade',
    domain_validity: 'Domínio',
    referential_integrity: 'Integridade Ref.',
    row_conservation: 'Conservação',
    quarantine_guardrail: 'Guardrail Quar.',
  };

  let state = {
    lakehouse: null,
    dagLayer: 'all',
    dailyMetric: 'revenue',
    benchMetric: 'latency',
  };

  function fmtInt(v) {
    return Math.round(Number(v) || 0).toLocaleString('pt-BR');
  }

  function fmtNum(v, d = 2) {
    return (Number(v) || 0).toLocaleString('pt-BR', {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  function fmtUsdCompact(v) {
    const n = Number(v) || 0;
    if (Math.abs(n) >= 1e6) {
      return '$' + fmtNum(n / 1e6, 2) + 'M';
    }
    return '$' + fmtNum(n, 2);
  }

  function fmtUsdFull(v) {
    return '$' + fmtNum(Number(v) || 0, 2);
  }

  function fmtPctFromRatio(r, d = 2) {
    return fmtNum((Number(r) || 0) * 100, d) + '%';
  }

  function fmtDuration(ms) {
    const n = Number(ms) || 0;
    if (n >= 1000) {
      return fmtNum(n / 1000, 2) + ' s';
    }
    return fmtNum(n, 1) + ' ms';
  }

  function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function renderTelemetry(lh) {
    const ds = lh.dataset;
    const qs = lh.quality_summary;
    const rc = qs.row_conservation;
    const lin = lh.lineage;

    const startDay = (lin.month_window.month_start || '').slice(0, 10);
    const endDay = (lin.month_window.month_end || '').slice(0, 10);
    setText('meta-window', startDay + ' \u2192 ' + endDay);
    setText('meta-build-time', fmtNum(lin.total_duration_ms / 1000, 2) + ' s');
    setText('header-contract-status', 'CONTRATOS ' + qs.passed_checks + '/' + qs.total_checks + ' ' + qs.status);

    setText('kpi-bronze', fmtInt(ds.bronze_rows));
    setText('kpi-silver', fmtInt(ds.silver_valid_rows));
    setText('kpi-silver-note', fmtPctFromRatio(rc.valid_rate, 2) + ' \u00B7 int_valid_trips');
    setText('kpi-quarantine', fmtInt(ds.silver_quarantine_rows));
    setText('kpi-quarantine-note', fmtPctFromRatio(rc.quarantine_rate, 2) + ' \u00B7 diff = ' + fmtInt(rc.difference));
    setText('kpi-contracts', qs.passed_checks + ' / ' + qs.total_checks);
    setText('kpi-revenue', fmtUsdCompact(ds.total_revenue_usd));
    setText('kpi-revenue-note', ds.gold_daily_kpis_rows + ' dias \u00B7 mart_daily_kpis');

    // Conservation equation box
    setText('eq-bronze', fmtInt(rc.bronze_rows));
    setText('eq-valid', fmtInt(rc.valid_rows));
    setText('eq-quarantine', fmtInt(rc.quarantine_rows));
    setText('leg-valid-pct', fmtPctFromRatio(rc.valid_rate, 2));
    setText('leg-quarantine-pct', fmtPctFromRatio(rc.quarantine_rate, 2));
    setText('leg-diff', fmtInt(rc.difference) + ' linhas');
    setText('conservation-badge', 'DIFF = ' + fmtInt(rc.difference) + ' \u00B7 ' + (rc.conserved ? 'CONSERVED' : 'DRIFT'));

    const validBar = document.getElementById('bar-valid-share');
    const quarBar = document.getElementById('bar-quarantine-share');
    if (validBar) validBar.style.width = (rc.valid_rate * 100).toFixed(2) + '%';
    if (quarBar) quarBar.style.width = (rc.quarantine_rate * 100).toFixed(2) + '%';
  }

  function renderQuarantineChart(lh) {
    const items = (lh.quality_summary.quarantine_breakdown || []).slice().reverse();
    const labels = items.map((d) => REASON_LABELS[d.rejection_reason] || d.rejection_reason);
    const counts = items.map((d) => d.row_count);
    const textLabels = items.map(
      (d) => fmtInt(d.row_count) + ' (' + fmtPctFromRatio(d.share_of_quarantine, 2) + ')'
    );
    const customData = items.map((d) => [
      fmtPctFromRatio(d.share_of_quarantine, 2),
      fmtPctFromRatio(d.share_of_bronze, 3),
    ]);

    const trace = {
      type: 'bar',
      orientation: 'h',
      y: labels,
      x: counts,
      text: textLabels,
      textposition: 'outside',
      cliponaxis: false,
      customdata: customData,
      marker: {
        color: items.map((d) => (d.row_count < 100 ? COLORS.sand : COLORS.warn)),
        line: { width: 0 },
      },
      textfont: {
        family: 'JetBrains Mono, monospace',
        size: 11,
        color: COLORS.ink,
      },
      hovertemplate:
        '<b>%{y}</b><br>' +
        'Registros: %{x:,}<br>' +
        'Share da Quarentena: %{customdata[0]}<br>' +
        'Share do Bronze: %{customdata[1]}<extra></extra>',
    };

    const maxCount = Math.max.apply(null, counts.concat([1]));
    const layout = {
      margin: { l: 158, r: 108, t: 10, b: 34 },
      xaxis: {
        title: { text: 'Registros rejeitados', font: { size: 11, color: COLORS.muted } },
        range: [0, maxCount * 1.38],
        gridcolor: COLORS.border,
        zerolinecolor: COLORS.border,
        tickformat: ',d',
      },
      yaxis: {
        automargin: false,
        showgrid: false,
        tickfont: { family: 'JetBrains Mono, monospace', size: 11, color: COLORS.sand },
      },
      bargap: 0.34,
    };

    window.PortfolioKit.renderPlot('chart-quarantine', [trace], layout);
  }

  function renderLineageTable(lh) {
    const tbody = document.getElementById('lineage-tbody');
    if (!tbody) return;

    const totalMs = lh.lineage.total_duration_ms || 1;
    setText('dag-total-sec', fmtNum(totalMs / 1000, 2) + ' s');

    const nodes = (lh.lineage.nodes || []).filter(
      (n) => state.dagLayer === 'all' || n.layer === state.dagLayer
    );

    tbody.innerHTML = nodes
      .map((node) => {
        const deps = node.depends_on && node.depends_on.length
          ? '\u2190 ' + node.depends_on.join(', ')
          : 'fonte bruta (Parquet / CSV)';
        const pctWidth = Math.max(4, Math.min(100, (node.duration_ms / totalMs) * 100));
        return (
          '<tr>' +
            '<td>' +
              '<span class="lh-model-name">' + node.name + '</span>' +
              '<span class="lh-model-deps">' + deps + '</span>' +
            '</td>' +
            '<td><span class="lh-layer-badge lh-layer-' + node.layer + '">' + node.layer + '</span></td>' +
            '<td class="num">' + fmtInt(node.row_count) + '</td>' +
            '<td class="num">' +
              '<div class="lh-time-cell">' +
                '<span>' + fmtDuration(node.duration_ms) + '</span>' +
                '<div class="lh-time-bar-track"><div class="lh-time-bar-fill" style="width:' + pctWidth.toFixed(1) + '%;"></div></div>' +
              '</div>' +
            '</td>' +
          '</tr>'
        );
      })
      .join('');
  }

  function renderContractsSummary(lh) {
    const qs = lh.quality_summary;
    setText('contracts-summary-pill', qs.passed_checks + ' / ' + qs.total_checks + ' ' + qs.status);

    const grid = document.getElementById('contracts-grid');
    if (!grid) return;

    const order = [
      'completeness',
      'uniqueness',
      'domain_validity',
      'referential_integrity',
      'row_conservation',
      'quarantine_guardrail',
    ];

    grid.innerHTML = order
      .map((key) => {
        const c = qs.categories[key] || { passed: 0, failed: 0 };
        const total = c.passed + c.failed;
        return (
          '<div class="lh-contract-cell">' +
            '<span class="lh-contract-name">' + (CONTRACT_LABELS[key] || key) + '</span>' +
            '<span class="lh-contract-score">' + c.passed + '/' + total + '</span>' +
          '</div>'
        );
      })
      .join('');
  }

  function renderDailyMonitor(lh) {
    const rows = lh.daily_kpis || [];
    if (!rows.length) return;

    const dates = rows.map((r) => r.pickup_date);
    const anomalies = rows.filter((r) => r.is_anomaly);
    const isRevenue = state.dailyMetric === 'revenue';

    // Update top summary strip
    const totalRev = rows.reduce((acc, r) => acc + r.total_revenue, 0);
    const totalTrips = rows.reduce((acc, r) => acc + r.trip_count, 0);

    if (isRevenue) {
      const peak = rows.reduce((a, b) => (b.total_revenue > a.total_revenue ? b : a), rows[0]);
      setText('daily-total-val', fmtUsdFull(totalRev));
      setText('daily-avg-val', fmtUsdFull(totalRev / rows.length));
      setText('daily-peak-val', peak.pickup_date + ' (' + fmtUsdCompact(peak.total_revenue) + ')');
    } else {
      const peak = rows.reduce((a, b) => (b.trip_count > a.trip_count ? b : a), rows[0]);
      setText('daily-total-val', fmtInt(totalTrips) + ' corridas');
      setText('daily-avg-val', fmtInt(totalTrips / rows.length) + ' / dia');
      setText('daily-peak-val', peak.pickup_date + ' (' + fmtInt(peak.trip_count) + ')');
    }
    setText('daily-anomalies-val', anomalies.length + ' dias sinalizados');

    const traces = [];
    if (isRevenue) {
      traces.push({
        type: 'bar',
        name: 'Receita Diária ($)',
        x: dates,
        y: rows.map((r) => r.total_revenue),
        marker: {
          color: rows.map((r) => (r.is_anomaly ? COLORS.warn : 'rgba(245, 196, 81, 0.34)')),
          line: {
            color: rows.map((r) => (r.is_anomaly ? COLORS.warn : COLORS.duckdb)),
            width: 1,
          },
        },
        customdata: rows.map((r) => [
          fmtInt(r.trip_count),
          fmtUsdFull(r.avg_fare),
          fmtPctFromRatio(r.avg_tip_pct, 1),
          fmtNum(r.revenue_zscore, 2),
          r.is_anomaly ? 'ANOMALIA (|z| >= 2)' : 'Normal',
        ]),
        hovertemplate:
          '<b>%{x}</b> (%{customdata[4]})<br>' +
          'Receita: $%{y:,.2f}<br>' +
          'Z-score 7d: %{customdata[3]}<br>' +
          'Corridas: %{customdata[0]}<br>' +
          'Tarifa média: %{customdata[1]} &middot; Gorjeta: %{customdata[2]}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'lines',
        name: 'Média Móvel 7d',
        x: dates,
        y: rows.map((r) => r.rolling_7d_revenue_avg),
        line: { color: COLORS.sand, width: 2, dash: 'dot' },
        hovertemplate: '<b>%{x}</b><br>Média Móvel 7d: $%{y:,.2f}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Anomalia (|z| >= 2)',
        x: anomalies.map((r) => r.pickup_date),
        y: anomalies.map((r) => r.total_revenue),
        marker: {
          color: COLORS.warn,
          size: 10,
          symbol: 'diamond',
          line: { color: '#111315', width: 1.5 },
        },
        customdata: anomalies.map((r) => [fmtNum(r.revenue_zscore, 2)]),
        hovertemplate: '<b>Anomalia %{x}</b><br>Receita: $%{y:,.2f}<br>Z-score: %{customdata[0]}<extra></extra>',
      });
    } else {
      traces.push({
        type: 'bar',
        name: 'Volume de Corridas',
        x: dates,
        y: rows.map((r) => r.trip_count),
        marker: {
          color: rows.map((r) => (r.is_anomaly ? COLORS.warn : 'rgba(56, 189, 248, 0.34)')),
          line: {
            color: rows.map((r) => (r.is_anomaly ? COLORS.warn : COLORS.polars)),
            width: 1,
          },
        },
        customdata: rows.map((r) => [
          fmtUsdFull(r.total_revenue),
          fmtNum(r.avg_duration_min, 1) + ' min',
          fmtPctFromRatio(r.airport_trip_share, 1),
          fmtNum(r.revenue_zscore, 2),
          r.is_anomaly ? 'ANOMALIA (|z| >= 2)' : 'Normal',
        ]),
        hovertemplate:
          '<b>%{x}</b> (%{customdata[4]})<br>' +
          'Corridas: %{y:,}<br>' +
          'Receita: %{customdata[0]} (z = %{customdata[3]})<br>' +
          'Duração média: %{customdata[1]} &middot; Aeroporto: %{customdata[2]}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Dia com Anomalia de Receita',
        x: anomalies.map((r) => r.pickup_date),
        y: anomalies.map((r) => r.trip_count),
        marker: {
          color: COLORS.warn,
          size: 10,
          symbol: 'diamond',
          line: { color: '#111315', width: 1.5 },
        },
        hovertemplate: '<b>Dia sinalizado %{x}</b><br>Corridas: %{y:,}<extra></extra>',
      });
    }

    const layout = {
      margin: { l: 74, r: 22, t: 18, b: 46 },
      legend: {
        orientation: 'h',
        x: 0,
        y: 1.12,
        font: { size: 11, color: COLORS.muted },
      },
      xaxis: {
        type: 'category',
        tickangle: -35,
        nticks: 16,
        showgrid: false,
        tickfont: { family: 'JetBrains Mono, monospace', size: 10, color: COLORS.muted },
      },
      yaxis: {
        title: {
          text: isRevenue ? 'Receita Diária (USD)' : 'Corridas Válidas / Dia',
          font: { size: 11, color: COLORS.muted },
        },
        tickprefix: isRevenue ? '$' : '',
        tickformat: isRevenue ? '~s' : ',d',
        gridcolor: COLORS.border,
        zerolinecolor: COLORS.border,
      },
      bargap: 0.24,
    };

    window.PortfolioKit.renderPlot('chart-daily-kpis', traces, layout);

    // Render anomaly callout strip
    const strip = document.getElementById('anomaly-strip');
    if (strip) {
      strip.innerHTML = anomalies
        .map((a) => {
          const zSign = a.revenue_zscore >= 0 ? '+' : '';
          const dirLabel = a.revenue_zscore >= 0 ? 'Pico acima da janela móvel 7d' : 'Queda abaixo da janela móvel 7d';
          return (
            '<div class="lh-anomaly-card">' +
              '<div class="lh-anomaly-top">' +
                '<span class="lh-anomaly-date">' + a.pickup_date + ' &middot; ' + dirLabel + '</span>' +
                '<span class="lh-anomaly-z">z = ' + zSign + fmtNum(a.revenue_zscore, 2) + '</span>' +
              '</div>' +
              '<p class="lh-anomaly-desc">' +
                'Receita ' + fmtUsdFull(a.total_revenue) +
                ' (MM7d ' + fmtUsdCompact(a.rolling_7d_revenue_avg) + ')' +
                ' &middot; ' + fmtInt(a.trip_count) + ' corridas' +
                ' &middot; Share aeroporto ' + fmtPctFromRatio(a.airport_trip_share, 1) +
              '</p>' +
            '</div>'
          );
        })
        .join('');
    }
  }

  function renderBenchmark(lh) {
    const bm = lh.benchmark;
    const polars = bm.engines.polars;
    const duckdb = bm.engines.duckdb;
    const isLatency = state.benchMetric === 'latency';

    setText('bench-speedup-pill', (bm.faster_engine || 'Polars').toUpperCase() + ' ' + fmtNum(bm.speedup_ratio, 2) + '\u00D7');
    setText(
      'bench-parity-pill',
      'PARIDADE ' + polars.output_groups + '/' + duckdb.output_groups + (bm.parity_verified ? ' OK' : ' DIFF')
    );
    setText('bench-rows-checked', fmtInt(bm.rows_processed));
    setText('bench-groups', fmtInt(polars.output_groups));
    setText('bench-runs', bm.n_runs + ' runs / engine');
    setText(
      'bench-chart-title',
      isLatency
        ? 'Latência Média em ' + bm.n_runs + ' Execuções (menor é melhor)'
        : 'Throughput Médio em ' + bm.n_runs + ' Execuções (maior é melhor)'
    );

    const xEngines = ['Polars LazyFrame', 'DuckDB SQL'];
    const yValues = isLatency
      ? [polars.avg_ms, duckdb.avg_ms]
      : [polars.throughput_rows_per_sec / 1e6, duckdb.throughput_rows_per_sec / 1e6];

    const barTexts = isLatency
      ? [fmtNum(polars.avg_ms, 2) + ' ms', fmtNum(duckdb.avg_ms, 2) + ' ms']
      : [fmtNum(polars.throughput_rows_per_sec / 1e6, 2) + 'M / s', fmtNum(duckdb.throughput_rows_per_sec / 1e6, 2) + 'M / s'];

    const traces = [
      {
        type: 'bar',
        name: isLatency ? 'Média (ms)' : 'Throughput (M linhas/s)',
        x: xEngines,
        y: yValues,
        width: 0.44,
        text: barTexts,
        textposition: 'outside',
        cliponaxis: false,
        marker: {
          color: [COLORS.polars, COLORS.duckdb],
        },
        textfont: {
          family: 'JetBrains Mono, monospace',
          size: 12,
          color: COLORS.ink,
        },
        hovertemplate: isLatency
          ? '<b>%{x}</b><br>Latência média: %{y:.2f} ms<extra></extra>'
          : '<b>%{x}</b><br>Throughput: %{y:.2f}M linhas/s<extra></extra>',
      },
    ];

    if (isLatency) {
      // Overlay individual runs as crisp dots to expose run-to-run variance transparently
      const runX = [];
      const runY = [];
      (polars.runs_ms || []).forEach((v) => {
        runX.push('Polars LazyFrame');
        runY.push(v);
      });
      (duckdb.runs_ms || []).forEach((v) => {
        runX.push('DuckDB SQL');
        runY.push(v);
      });
      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Runs individuais',
        x: runX,
        y: runY,
        marker: {
          color: COLORS.ink,
          size: 7,
          symbol: 'circle-open',
          line: { color: COLORS.ink, width: 1.5 },
        },
        hovertemplate: '<b>%{x}</b><br>Run individual: %{y:.2f} ms<extra></extra>',
      });
    }

    const maxVal = isLatency
      ? Math.max(polars.max_ms, duckdb.max_ms) * 1.15
      : Math.max(yValues[0], yValues[1]) * 1.24;

    const layout = {
      margin: { l: 64, r: 22, t: 24, b: 36 },
      legend: {
        orientation: 'h',
        x: 0,
        y: 1.15,
        font: { size: 11, color: COLORS.muted },
      },
      xaxis: {
        showgrid: false,
        tickfont: { family: 'JetBrains Mono, monospace', size: 11, color: COLORS.ink },
      },
      yaxis: {
        title: {
          text: isLatency ? 'Milissegundos (ms)' : 'Milhões de linhas / s',
          font: { size: 11, color: COLORS.muted },
        },
        range: [0, maxVal],
        gridcolor: COLORS.border,
        zerolinecolor: COLORS.border,
      },
    };

    window.PortfolioKit.renderPlot('chart-benchmark', traces, layout);

    // Populate benchmark summary table
    const tbody = document.getElementById('bench-tbody');
    if (tbody) {
      const rowsData = [
        { name: 'Polars LazyFrame', color: COLORS.polars, d: polars },
        { name: 'DuckDB SQL', color: COLORS.duckdb, d: duckdb },
      ];
      tbody.innerHTML = rowsData
        .map((item) => {
          return (
            '<tr>' +
              '<td><span class="lh-engine-tag"><i class="lh-engine-swatch" style="background:' + item.color + ';"></i>' + item.name + '</span></td>' +
              '<td class="num">' + fmtNum(item.d.avg_ms, 2) + '</td>' +
              '<td class="num">' + fmtNum(item.d.min_ms, 1) + ' / ' + fmtNum(item.d.max_ms, 1) + '</td>' +
              '<td class="num">' + fmtNum(item.d.throughput_rows_per_sec / 1e6, 2) + 'M/s</td>' +
              '<td class="num">' + fmtInt(item.d.output_groups) + '</td>' +
            '</tr>'
          );
        })
        .join('');
    }
  }

  function bindControls() {
    // DAG layer filter buttons
    document.querySelectorAll('[data-layer]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-layer]').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        state.dagLayer = btn.getAttribute('data-layer') || 'all';
        if (state.lakehouse) renderLineageTable(state.lakehouse);
      });
    });

    // Daily KPI metric toggle
    document.querySelectorAll('[data-metric]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-metric]').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        state.dailyMetric = btn.getAttribute('data-metric') || 'revenue';
        if (state.lakehouse) renderDailyMonitor(state.lakehouse);
      });
    });

    // Benchmark metric toggle
    document.querySelectorAll('[data-bench]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-bench]').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        state.benchMetric = btn.getAttribute('data-bench') || 'latency';
        if (state.lakehouse) renderBenchmark(state.lakehouse);
      });
    });
  }

  async function init() {
    if (!window.PortfolioKit) return;

    window.PortfolioKit.renderNav('lakehouse', '..');
    window.PortfolioKit.renderFooter(
      '..',
      { label: '04 Hybrid RAG & Eval', href: '../rag-eval/' },
      null
    );

    bindControls();

    try {
      const data = await window.PortfolioKit.loadData('../data/portfolio_data.json');
      const lh = data && data.lakehouse;
      if (!lh) {
        throw new Error('Bloco lakehouse ausente em portfolio_data.json.');
      }
      state.lakehouse = lh;
      renderTelemetry(lh);
      renderQuarantineChart(lh);
      renderLineageTable(lh);
      renderContractsSummary(lh);
      renderDailyMonitor(lh);
      renderBenchmark(lh);
    } catch (err) {
      const errEl = document.getElementById('lh-error');
      if (errEl) {
        errEl.hidden = false;
        errEl.textContent = 'Erro ao carregar telemetria do Lakehouse: ' + (err && err.message ? err.message : String(err));
      }
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
