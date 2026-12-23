(function () {
  'use strict';

  const STRATEGY_META = {
    bm25_only: {
      label: 'BM25 Only',
      short: 'BM25',
      color: '#475569'
    },
    dense_only: {
      label: 'Dense Only (LSA-128d)',
      short: 'Dense',
      color: '#B45309'
    },
    hybrid_rrf: {
      label: 'Hybrid RRF (k=60)',
      short: 'Hybrid RRF',
      color: '#64748B'
    },
    hybrid_rrf_rerank: {
      label: 'Hybrid RRF + Rerank',
      short: 'Hybrid + Rerank',
      color: '#9A4B16'
    }
  };

  const STRATEGY_ORDER = ['bm25_only', 'dense_only', 'hybrid_rrf', 'hybrid_rrf_rerank'];

  let ragData = null;
  let activeStrategies = new Set(STRATEGY_ORDER);
  let selectedCategory = 'ALL';
  let searchQuery = '';

  function fmtDec(v, decimals = 4) {
    return Number(v).toFixed(decimals).replace('.', ',');
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function getActiveKeys() {
    return STRATEGY_ORDER.filter((k) => activeStrategies.has(k));
  }

  function renderMetricsChart() {
    const keys = getActiveKeys();
    const metricDefs = [
      { key: 'recall_at_1', label: 'Recall@1' },
      { key: 'recall_at_5', label: 'Recall@5' },
      { key: 'mrr_at_10', label: 'MRR@10' },
      { key: 'ndcg_at_5', label: 'NDCG@5' },
      { key: 'abstention_accuracy', label: 'Abstention Acc.' }
    ];

    const traces = keys.map((stratKey) => {
      const m = ragData.metrics[stratKey];
      const meta = STRATEGY_META[stratKey];
      return {
        x: metricDefs.map((d) => d.label),
        y: metricDefs.map((d) => m[d.key]),
        type: 'bar',
        name: meta.short,
        marker: { color: meta.color, opacity: stratKey === 'hybrid_rrf_rerank' ? 0.95 : 0.82 },
        hovertemplate: `${meta.label}<br>%{x}: %{y:.4f}<extra></extra>`
      };
    });

    const layout = {
      barmode: 'group',
      margin: { t: 28, r: 16, b: 46, l: 48 },
      legend: { orientation: 'h', y: 1.15, x: 0 },
      yaxis: {
        title: { text: 'Score (0 – 1)', standoff: 8 },
        range: [0.55, 1.04],
        tickformat: '.2f'
      },
      xaxis: { showgrid: false }
    };

    window.PortfolioKit.renderPlot('rag-metrics-chart', traces, layout);
  }

  function renderParetoChart() {
    const keys = getActiveKeys();
    const points = keys.map((k) => ({
      key: k,
      label: STRATEGY_META[k].short,
      full: STRATEGY_META[k].label,
      color: STRATEGY_META[k].color,
      latency: ragData.metrics[k].avg_latency_ms,
      mrr: ragData.metrics[k].mrr_at_10,
      recall1: ragData.metrics[k].recall_at_1
    }));

    const sorted = [...points].sort((a, b) => a.latency - b.latency);

    const traces = [
      {
        x: sorted.map((p) => p.latency),
        y: sorted.map((p) => p.mrr),
        type: 'scatter',
        mode: 'lines',
        showlegend: false,
        line: { color: '#CEC7B8', width: 1.5, dash: 'dot' },
        hoverinfo: 'skip'
      },
      {
        x: points.map((p) => p.latency),
        y: points.map((p) => p.mrr),
        text: points.map((p) => p.label),
        textposition: points.map((p) => (p.key === 'bm25_only' ? 'bottom right' : 'top center')),
        textfont: { family: 'JetBrains Mono, monospace', size: 11, color: '#18181B' },
        type: 'scatter',
        mode: 'markers+text',
        showlegend: false,
        marker: {
          size: points.map((p) => (p.key === 'hybrid_rrf_rerank' ? 13 : 11)),
          color: points.map((p) => p.color),
          line: { color: '#FCFBF8', width: 2 }
        },
        customdata: points.map((p) => [p.full, p.recall1]),
        hovertemplate: '%{customdata[0]}<br>Latência: %{x:.2f} ms<br>MRR@10: %{y:.4f}<br>Recall@1: %{customdata[1]:.4f}<extra></extra>'
      }
    ];

    const layout = {
      margin: { t: 24, r: 28, b: 46, l: 54 },
      xaxis: {
        title: { text: 'Latência média de recuperação (ms)', standoff: 10 },
        range: [-2.5, 49],
        zeroline: false
      },
      yaxis: {
        title: { text: 'MRR@10', standoff: 8 },
        range: [0.72, 1.04],
        tickformat: '.2f'
      }
    };

    window.PortfolioKit.renderPlot('rag-pareto-chart', traces, layout);
  }

  function renderBenchmarkTable() {
    const keys = getActiveKeys();
    const tbody = document.getElementById('rag-benchmark-body');
    tbody.innerHTML = keys.map((k) => {
      const m = ragData.metrics[k];
      const highlight = k === 'hybrid_rrf_rerank' ? ' class="strat-row-highlight"' : '';
      return `
        <tr${highlight}>
          <td class="strat-cell">${STRATEGY_META[k].label}</td>
          <td class="num">${fmtDec(m.recall_at_1, 4)}</td>
          <td class="num">${fmtDec(m.recall_at_5, 4)}</td>
          <td class="num"><strong>${fmtDec(m.mrr_at_10, 4)}</strong></td>
          <td class="num">${fmtDec(m.ndcg_at_5, 4)}</td>
          <td class="num">${fmtDec(m.cites_gold_doc_rate, 4)}</td>
          <td class="num">${fmtDec(m.abstention_accuracy, 4)}</td>
          <td class="num">${fmtDec(m.faithfulness, 4)}</td>
          <td class="num">${fmtDec(m.avg_latency_ms, 2)}</td>
          <td class="num">${fmtDec(m.avg_e2e_latency_ms, 2)}</td>
        </tr>
      `;
    }).join('');
  }

  function renderBenchmarkViews() {
    renderMetricsChart();
    renderParetoChart();
    renderBenchmarkTable();
  }

  function renderPapersTable() {
    const papers = ragData.sample_papers || [];
    const q = searchQuery.trim().toLowerCase();

    const filtered = papers.filter((p) => {
      const catMatch = selectedCategory === 'ALL' || p.primary_category === selectedCategory;
      if (!catMatch) return false;
      if (!q) return true;
      const haystack = `${p.arxiv_id} ${p.title} ${p.authors} ${p.primary_category} ${p.summary_excerpt}`.toLowerCase();
      return haystack.includes(q);
    });

    setText(
      'rag-papers-count',
      `Exibindo ${filtered.length} de ${papers.length} papers da amostra exportada`
    );

    const tbody = document.getElementById('rag-papers-body');
    if (filtered.length === 0) {
      const catCountObj = (ragData.category_distribution || []).find((c) => c.category === selectedCategory);
      const extraNote = selectedCategory !== 'ALL' && catCountObj
        ? ` A categoria ${selectedCategory} possui ${catCountObj.count} papers no corpus completo de ${ragData.corpus.n_documents} documentos em DuckDB, mas nenhum compõe os ${papers.length} exemplares da amostra JSON.`
        : '';
      tbody.innerHTML = `
        <tr>
          <td colspan="5" class="empty-cell">
            Nenhum paper encontrado para o filtro atual.${escapeHtml(extraNote)}
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = filtered.map((p) => `
      <tr>
        <td>
          <a class="arxiv-link" href="https://arxiv.org/abs/${encodeURIComponent(p.arxiv_id)}" target="_blank" rel="noopener noreferrer">${escapeHtml(p.arxiv_id)} ↗</a>
        </td>
        <td>
          <div class="paper-title">${escapeHtml(p.title)}</div>
          <div class="paper-authors">${escapeHtml(p.authors)}</div>
        </td>
        <td><span class="cat-badge">${escapeHtml(p.primary_category)}</span></td>
        <td class="num">${escapeHtml(p.published)}</td>
        <td class="num">${p.n_chunks}</td>
      </tr>
    `).join('');
  }

  function bindEvents() {
    document.querySelectorAll('#rag-strategy-toggles .strat-toggle').forEach((btn) => {
      btn.addEventListener('click', () => {
        const key = btn.dataset.strategy;
        if (activeStrategies.has(key)) {
          if (activeStrategies.size === 1) return;
          activeStrategies.delete(key);
          btn.classList.remove('is-active');
        } else {
          activeStrategies.add(key);
          btn.classList.add('is-active');
        }
        renderBenchmarkViews();
      });
    });

    document.querySelectorAll('#rag-cat-filters .cat-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        selectedCategory = btn.dataset.cat;
        document.querySelectorAll('#rag-cat-filters .cat-btn').forEach((b) => {
          b.classList.toggle('is-active', b.dataset.cat === selectedCategory);
        });
        renderPapersTable();
      });
    });

    document.getElementById('rag-search').addEventListener('input', (ev) => {
      searchQuery = ev.target.value || '';
      renderPapersTable();
    });
  }

  async function init() {
    window.PortfolioKit.renderNav('rag', '..');
    window.PortfolioKit.renderFooter(
      '..',
      { label: '03 A/B Lab', href: '../ab-testing/' },
      { label: '05 Lakehouse', href: '../lakehouse/' }
    );

    bindEvents();

    const data = await window.PortfolioKit.loadData('../data/portfolio_data.json');
    ragData = data.rag;

    setText('meta-docs', String(ragData.corpus.n_documents));
    setText('meta-chunks', String(ragData.corpus.n_chunks));
    setText('meta-queries', String(ragData.golden.n_queries));
    setText('meta-split', `${ragData.golden.n_answerable} respondíveis + ${ragData.golden.n_unanswerable} OOD`);
    setText('meta-backend', ragData.embedder_backend);

    if (ragData.honest_note) {
      setText('rag-honest-note', ragData.honest_note);
    }

    const cfg = ragData.config;
    const cfgStrip = document.getElementById('rag-config-strip');
    if (cfgStrip && cfg) {
      cfgStrip.innerHTML = [
        `<span>BM25: k1=${fmtDec(cfg.bm25.k1, 1)} · b=${fmtDec(cfg.bm25.b, 2)}</span>`,
        `<span>RRF: k=${cfg.rrf_k}</span>`,
        `<span>Rerank pool: ${cfg.rerank_pool}</span>`,
        `<span>Abstain threshold: ${fmtDec(cfg.abstain_threshold, 2)}</span>`
      ].join('');
    }

    const topCats = (ragData.category_distribution || [])
      .filter((c) => ['cs.LG', 'cs.CL', 'cs.AI', 'cs.CV', 'stat.ML'].includes(c.category))
      .map((c) => `${c.count} ${c.category}`)
      .join(' · ');
    if (topCats) {
      setText('rag-corpus-dist', `Corpus completo (${ragData.corpus.n_documents}): ${topCats}`);
    }

    renderBenchmarkViews();
    renderPapersTable();
  }

  document.addEventListener('DOMContentLoaded', init);
})();
