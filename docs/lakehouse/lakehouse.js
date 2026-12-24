/* Lakehouse Medallion — boletim-estrutural */
(function () {
  'use strict';

  const COLORS = {
    ink: '#111820',
    muted: '#42505F',
    border: '#C7D1DC',
    accent: '#B91C1C',
    positive: '#0F5132',
    slate: '#64748B',
    barNeutral: '#CBD5E1',
    polars: '#111820',
    duckdb: '#64748B',
  };

  const REASON_LABELS = {
    non_positive_distance: 'distância \u2264 0',
    non_positive_fare: 'tarifa \u2264 0',
    invalid_trip_duration: 'duração inválida',
    unknown_or_null_zone: 'zona nula/desc.',
    out_of_month_pickup: 'fora do mês',
  };

  const CONTRACT_LABELS = {
    completeness: 'Completude',
    uniqueness: 'Unicidade',
    domain_validity: 'Domínio',
    referential_integrity: 'Integridade',
    row_conservation: 'Conservação',
    quarantine_guardrail: 'Guardrail',
  };

  const state = {
    lakehouse: null,
    dagLayer: 'all',
    dailyMetric: 'revenue',
    benchMetric: 'latency',
  };

  function fmtInt(v) {
    return Math.round(Number(v) || 0).toLocaleString('pt-BR');
  }

  function fmtNum(v, d) {
    const digits = typeof d === 'number' ? d : 2;
    return (Number(v) || 0).toLocaleString('pt-BR', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtUsd(v) {
    return '$' + (Number(v) || 0).toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  function fmtUsdCompact(v) {
    const n = Number(v) || 0;
    if (Math.abs(n) >= 1e6) {
      return '$' + fmtNum(n / 1e6, 2) + 'M';
    }
    return fmtUsd(n);
  }

  function fmtPctFromRatio(r, d) {
    return fmtNum((Number(r) || 0) * 100, typeof d === 'number' ? d : 2) + '%';
  }

  function fmtDuration(ms) {
    const n = Number(ms) || 0;
    if (n >= 1000) return fmtNum(n / 1000, 2) + ' s';
    return fmtNum(n, 1) + ' ms';
  }

  function fmtIsoShort(iso) {
    const parts = String(iso || '').split('-');
    if (parts.length === 3) return parts[2] + '/' + parts[1];
    return iso;
  }

  function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function renderPipelineStages(lh) {
    const ds = lh.dataset;
    const qs = lh.quality_summary;
    const rc = qs.row_conservation;
    const lin = lh.lineage;

    const startDay = (lin.month_window.month_start || '').slice(0, 10);
    const endDay = (lin.month_window.month_end || '').slice(0, 10);
    setText('meta-window', startDay + ' \u2192 ' + endDay);
    setText('meta-build-time', fmtNum(lin.total_duration_ms / 1000, 2) + ' s');
    setText('meta-contracts', qs.passed_checks + '/' + qs.total_checks + ' ' + qs.status);

    // Bronze
    setText('stage-bronze-rows', fmtInt(ds.bronze_rows));
    setText('stage-zones-rows', fmtInt(ds.taxi_zones_rows) + ' zonas');

    // Silver
    setText('stage-diff-tag', 'diff = ' + fmtInt(rc.difference));
    setText('stage-silver-valid', fmtInt(ds.silver_valid_rows));
    setText('stage-silver-valid-pct', 'válidas (' + fmtPctFromRatio(rc.valid_rate, 2) + ')');
    setText(
      'stage-quarantine-val',
      fmtInt(ds.silver_quarantine_rows) + ' (' + fmtPctFromRatio(rc.quarantine_rate, 2) + ')'
    );
    setText('stage-diff-val', fmtInt(rc.difference) + ' linhas');

    const validBar = document.getElementById('bar-valid-share');
    const quarBar = document.getElementById('bar-quarantine-share');
    if (validBar) validBar.style.width = (rc.valid_rate * 100).toFixed(2) + '%';
    if (quarBar) quarBar.style.width = (rc.quarantine_rate * 100).toFixed(2) + '%';

    // Gold
    setText('stage-contracts-tag', qs.passed_checks + '/' + qs.total_checks + ' ' + qs.status);
    setText('stage-gold-revenue', fmtUsd(ds.total_revenue_usd));
    setText(
      'stage-gold-marts',
      fmtInt(ds.gold_daily_kpis_rows) + ' dias \u00B7 ' + fmtInt(ds.gold_hourly_demand_rows) + ' faixas'
    );
    setText('stage-gold-corridors', fmtInt(ds.gold_zone_corridors_rows) + ' pares');
    setText('quarantine-total-tag', fmtInt(ds.silver_quarantine_rows) + ' linhas');
  }

  function renderQuarantineChart(lh) {
    const items = (lh.quality_summary.quarantine_breakdown || []).slice().reverse();
    const isNarrow = window.innerWidth <= 560;
    const labels = items.map((d) => REASON_LABELS[d.rejection_reason] || d.rejection_reason);
    const counts = items.map((d) => d.row_count);
    const textLabels = items.map((d) =>
      isNarrow
        ? fmtInt(d.row_count)
        : fmtInt(d.row_count) + ' (' + fmtPctFromRatio(d.share_of_quarantine, 1) + ')'
    );
    const customData = items.map((d) => [
      d.rejection_reason,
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
        color: items.map((d, idx) => (idx === items.length - 1 ? COLORS.accent : COLORS.ink)),
        line: { width: 0 },
      },
      textfont: {
        family: 'IBM Plex Sans, sans-serif',
        size: isNarrow ? 10 : 11,
        color: COLORS.ink,
      },
      hovertemplate:
        '<b>%{customdata[0]}</b><br>' +
        'Registros: %{x:,}<br>' +
        'Share quarentena: %{customdata[1]}<br>' +
        'Share Bronze: %{customdata[2]}<extra></extra>',
    };

    const maxCount = Math.max.apply(null, counts.concat([1]));
    const layout = {
      margin: { l: isNarrow ? 116 : 138, r: isNarrow ? 56 : 98, t: 8, b: 48 },
      xaxis: {
        title: { text: 'Registros rejeitados', standoff: 12, font: { size: 11, color: COLORS.muted } },
        range: [0, maxCount * (isNarrow ? 1.34 : 1.44)],
        tickformat: ',d',
      },
      yaxis: {
        showgrid: false,
        ticksuffix: '  ',
        tickfont: { family: 'IBM Plex Sans, sans-serif', size: isNarrow ? 10 : 11, color: COLORS.ink },
      },
      bargap: 0.34,
    };

    window.PortfolioKit.renderPlot('chart-quarantine', [trace], layout);
  }

  function renderContractsGrid(lh) {
    const qs = lh.quality_summary;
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
            '<td class="hide-sm"><span class="lh-layer-tag is-' + node.layer + '">' + node.layer + '</span></td>' +
            '<td class="num hide-sm">' + fmtInt(node.row_count) + '</td>' +
            '<td class="num">' +
              '<div class="lh-time-cell">' +
                '<span>' + fmtDuration(node.duration_ms) + '</span>' +
                '<div class="lh-time-track" aria-hidden="true"><div class="lh-time-fill" style="width:' + pctWidth.toFixed(1) + '%;"></div></div>' +
              '</div>' +
            '</td>' +
          '</tr>'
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

    const totalRev = rows.reduce((acc, r) => acc + r.total_revenue, 0);
    const totalTrips = rows.reduce((acc, r) => acc + r.trip_count, 0);

    if (isRevenue) {
      const peak = rows.reduce((a, b) => (b.total_revenue > a.total_revenue ? b : a), rows[0]);
      setText('daily-total-val', fmtUsd(totalRev));
      setText('daily-avg-val', fmtUsd(totalRev / rows.length));
      setText('daily-peak-val', fmtIsoShort(peak.pickup_date) + ' (' + fmtUsdCompact(peak.total_revenue) + ')');
    } else {
      const peak = rows.reduce((a, b) => (b.trip_count > a.trip_count ? b : a), rows[0]);
      setText('daily-total-val', fmtInt(totalTrips));
      setText('daily-avg-val', fmtInt(totalTrips / rows.length) + '/dia');
      setText('daily-peak-val', fmtIsoShort(peak.pickup_date) + ' (' + fmtInt(peak.trip_count) + ')');
    }
    setText('daily-anomalies-val', anomalies.length + ' dias');

    const isNarrow = window.innerWidth < 540;
    const traces = [];
    if (isRevenue) {
      traces.push({
        type: 'bar',
        name: isNarrow ? 'Receita ($)' : 'Receita diária ($)',
        x: dates,
        y: rows.map((r) => r.total_revenue),
        marker: {
          color: rows.map((r) => (r.is_anomaly ? COLORS.accent : COLORS.barNeutral)),
          line: {
            color: rows.map((r) => (r.is_anomaly ? COLORS.accent : COLORS.slate)),
            width: 1,
          },
        },
        customdata: rows.map((r) => [
          fmtInt(r.trip_count),
          fmtUsd(r.avg_fare),
          fmtPctFromRatio(r.avg_tip_pct, 1),
          fmtNum(r.revenue_zscore, 2),
          r.is_anomaly ? 'ANOMALIA (|z| \u2265 2)' : 'Normal',
        ]),
        hovertemplate:
          '<b>%{x|%d/%m/%Y}</b> (%{customdata[4]})<br>' +
          'Receita: $%{y:,.2f}<br>' +
          'Z-score 7d: %{customdata[3]}<br>' +
          'Corridas: %{customdata[0]}<br>' +
          'Tarifa média: %{customdata[1]} \u00B7 Gorjeta: %{customdata[2]}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'lines',
        name: isNarrow ? 'MM 7d' : 'Média móvel 7d',
        x: dates,
        y: rows.map((r) => r.rolling_7d_revenue_avg),
        line: { color: COLORS.ink, width: 2 },
        hovertemplate: '<b>%{x|%d/%m/%Y}</b><br>Média móvel 7d: $%{y:,.2f}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: isNarrow ? 'Anomalia' : 'Anomalia (|z| \u2265 2)',
        x: anomalies.map((r) => r.pickup_date),
        y: anomalies.map((r) => r.total_revenue),
        marker: {
          color: COLORS.accent,
          size: 10,
          symbol: 'diamond',
          line: { color: '#FFFFFF', width: 1.5 },
        },
        customdata: anomalies.map((r) => [fmtNum(r.revenue_zscore, 2)]),
        hovertemplate: '<b>Anomalia %{x|%d/%m/%Y}</b><br>Receita: $%{y:,.2f}<br>Z-score: %{customdata[0]}<extra></extra>',
      });
    } else {
      traces.push({
        type: 'bar',
        name: isNarrow ? 'Corridas' : 'Corridas válidas',
        x: dates,
        y: rows.map((r) => r.trip_count),
        marker: {
          color: rows.map((r) => (r.is_anomaly ? COLORS.accent : COLORS.barNeutral)),
          line: {
            color: rows.map((r) => (r.is_anomaly ? COLORS.accent : COLORS.ink)),
            width: 1,
          },
        },
        customdata: rows.map((r) => [
          fmtUsd(r.total_revenue),
          fmtNum(r.avg_duration_min, 1) + ' min',
          fmtPctFromRatio(r.airport_trip_share, 1),
          fmtNum(r.revenue_zscore, 2),
          r.is_anomaly ? 'ANOMALIA (|z| \u2265 2)' : 'Normal',
        ]),
        hovertemplate:
          '<b>%{x|%d/%m/%Y}</b> (%{customdata[4]})<br>' +
          'Corridas: %{y:,}<br>' +
          'Receita: %{customdata[0]} (z = %{customdata[3]})<br>' +
          'Duração média: %{customdata[1]} \u00B7 Aeroporto: %{customdata[2]}<extra></extra>',
      });

      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: isNarrow ? 'Anomalia' : 'Dia sinalizado (|z| \u2265 2)',
        x: anomalies.map((r) => r.pickup_date),
        y: anomalies.map((r) => r.trip_count),
        marker: {
          color: COLORS.accent,
          size: 10,
          symbol: 'diamond',
          line: { color: '#FFFFFF', width: 1.5 },
        },
        hovertemplate: '<b>Dia sinalizado %{x|%d/%m/%Y}</b><br>Corridas: %{y:,}<extra></extra>',
      });
    }

    const layout = {
      margin: { l: isNarrow ? 54 : 64, r: 16, t: isNarrow ? 58 : 34, b: 42 },
      legend: {
        orientation: 'h',
        x: 0,
        y: 1.04,
        yanchor: 'bottom',
        font: { size: isNarrow ? 10 : 11, color: COLORS.muted },
      },
      xaxis: {
        type: 'date',
        tickformat: '%d/%m',
        showgrid: false,
      },
      yaxis: {
        title: {
          text: isRevenue ? 'Receita diária (USD)' : 'Corridas válidas / dia',
          standoff: 8,
          font: { size: 11, color: COLORS.muted },
        },
        tickprefix: isRevenue ? '$' : '',
        tickformat: isRevenue ? '~s' : ',d',
      },
      bargap: 0.24,
    };

    window.PortfolioKit.renderPlot('chart-daily-kpis', traces, layout);

    const strip = document.getElementById('anomaly-strip');
    if (strip) {
      strip.innerHTML = anomalies
        .map((a) => {
          const zSign = a.revenue_zscore >= 0 ? '+' : '';
          const dirLabel = a.revenue_zscore >= 0
            ? 'Pico acima da média móvel 7d'
            : 'Queda abaixo da média móvel 7d';
          return (
            '<div class="lh-anomaly-card">' +
              '<div class="lh-anomaly-top">' +
                '<span class="lh-anomaly-date">' + a.pickup_date + ' \u00B7 ' + dirLabel + '</span>' +
                '<span class="lh-anomaly-z">z = ' + zSign + fmtNum(a.revenue_zscore, 2) + '</span>' +
              '</div>' +
              '<p class="lh-anomaly-desc">' +
                'Receita ' + fmtUsd(a.total_revenue) +
                ' (MM7d ' + fmtUsdCompact(a.rolling_7d_revenue_avg) + ')' +
                ' \u00B7 ' + fmtInt(a.trip_count) + ' corridas' +
                ' \u00B7 Aeroporto ' + fmtPctFromRatio(a.airport_trip_share, 1) +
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

    setText('bench-speedup-pill', (bm.faster_engine || 'Polars') + ' ' + fmtNum(bm.speedup_ratio, 2) + '\u00D7');
    setText(
      'bench-parity-pill',
      'Paridade ' + polars.output_groups + '/' + duckdb.output_groups + (bm.parity_verified ? ' OK' : ' DIFF')
    );
    setText('bench-rows-checked', fmtInt(bm.rows_processed));
    setText('bench-groups', fmtInt(polars.output_groups) + ' / ' + fmtInt(duckdb.output_groups));
    setText('bench-runs', bm.n_runs + ' runs / engine');
    setText(
      'bench-chart-title',
      isLatency
        ? 'Latência média em ' + bm.n_runs + ' execuções (menor é melhor)'
        : 'Throughput médio em ' + bm.n_runs + ' execuções (maior é melhor)'
    );

    const isNarrow = window.innerWidth < 540;
    const xPos = [0, 1];
    const xLabels = ['Polars LazyFrame', 'DuckDB SQL'];
    const yValues = isLatency
      ? [polars.avg_ms, duckdb.avg_ms]
      : [polars.throughput_rows_per_sec / 1e6, duckdb.throughput_rows_per_sec / 1e6];

    const barTexts = isLatency
      ? [fmtNum(polars.avg_ms, 1) + ' ms', fmtNum(duckdb.avg_ms, 1) + ' ms']
      : [fmtNum(polars.throughput_rows_per_sec / 1e6, 2) + 'M/s', fmtNum(duckdb.throughput_rows_per_sec / 1e6, 2) + 'M/s'];

    const traces = [
      {
        type: 'bar',
        name: isLatency ? 'Média (ms)' : 'Throughput (M/s)',
        x: xPos,
        y: yValues,
        width: 0.36,
        text: barTexts,
        textposition: 'outside',
        cliponaxis: false,
        customdata: xLabels,
        marker: {
          color: [COLORS.polars, COLORS.duckdb],
        },
        textfont: {
          family: 'IBM Plex Sans, sans-serif',
          size: 12,
          color: COLORS.ink,
        },
        hovertemplate: isLatency
          ? '<b>%{customdata}</b><br>Latência média: %{y:.2f} ms<extra></extra>'
          : '<b>%{customdata}</b><br>Throughput: %{y:.2f}M linhas/s<extra></extra>',
      },
    ];

    if (isLatency) {
      const offsets = [0.26, 0.31, 0.36];
      const runX = [];
      const runY = [];
      const runEngine = [];
      (polars.runs_ms || []).forEach((v, idx) => {
        runX.push(0 + offsets[idx % offsets.length]);
        runY.push(v);
        runEngine.push('Polars LazyFrame');
      });
      (duckdb.runs_ms || []).forEach((v, idx) => {
        runX.push(1 + offsets[idx % offsets.length]);
        runY.push(v);
        runEngine.push('DuckDB SQL');
      });
      traces.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Runs individuais',
        x: runX,
        y: runY,
        customdata: runEngine,
        marker: {
          color: COLORS.accent,
          size: 8,
          symbol: 'circle-open',
          line: { color: COLORS.accent, width: 2 },
        },
        hovertemplate: '<b>%{customdata}</b><br>Run individual: %{y:.2f} ms<extra></extra>',
      });
    }

    const maxVal = isLatency
      ? Math.max(polars.max_ms, duckdb.max_ms) * 1.18
      : Math.max(yValues[0], yValues[1]) * 1.24;

    const layout = {
      margin: { l: 58, r: 16, t: isNarrow ? 50 : 34, b: 36 },
      legend: {
        orientation: 'h',
        x: 0,
        y: 1.04,
        yanchor: 'bottom',
        font: { size: isNarrow ? 10 : 11, color: COLORS.muted },
      },
      xaxis: {
        showgrid: false,
        tickmode: 'array',
        tickvals: xPos,
        ticktext: xLabels,
        range: [-0.45, 1.55],
        tickfont: { family: 'IBM Plex Sans, sans-serif', size: 11, color: COLORS.ink },
      },
      yaxis: {
        title: {
          text: isLatency ? 'Milissegundos (ms)' : 'Milhões de linhas / s',
          standoff: 8,
          font: { size: 11, color: COLORS.muted },
        },
        range: [0, maxVal],
      },
    };

    window.PortfolioKit.renderPlot('chart-benchmark', traces, layout);

    const tbody = document.getElementById('bench-tbody');
    if (tbody) {
      const rowsData = [
        { name: 'Polars', color: COLORS.polars, d: polars },
        { name: 'DuckDB', color: COLORS.duckdb, d: duckdb },
      ];
      tbody.innerHTML = rowsData
        .map((item) => {
          return (
            '<tr>' +
              '<td><span class="lh-engine-name"><i class="lh-engine-swatch" style="background:' + item.color + ';" aria-hidden="true"></i>' + item.name + '</span></td>' +
              '<td class="num">' + fmtNum(item.d.avg_ms, 1) + '</td>' +
              '<td class="num hide-sm">' + fmtNum(item.d.min_ms, 1) + ' / ' + fmtNum(item.d.max_ms, 1) + '</td>' +
              '<td class="num">' + fmtNum(item.d.throughput_rows_per_sec / 1e6, 2) + 'M/s</td>' +
            '</tr>'
          );
        })
        .join('');
    }
  }

  function bindControls() {
    document.querySelectorAll('[data-layer]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-layer]').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        state.dagLayer = btn.getAttribute('data-layer') || 'all';
        if (state.lakehouse) renderLineageTable(state.lakehouse);
      });
    });

    document.querySelectorAll('[data-metric]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-metric]').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        state.dailyMetric = btn.getAttribute('data-metric') || 'revenue';
        if (state.lakehouse) renderDailyMonitor(state.lakehouse);
      });
    });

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
      { label: 'Hybrid RAG & Avaliação', href: '../rag-eval/' },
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
      renderPipelineStages(lh);
      renderQuarantineChart(lh);
      renderContractsGrid(lh);
      renderLineageTable(lh);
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
