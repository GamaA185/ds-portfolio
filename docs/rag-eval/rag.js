(function () {
  'use strict';

  const K = window.PortfolioKit;
  const $ = (id) => document.getElementById(id);
  const PT = (v, d) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });

  const STRATEGIES = [
    { key: 'bm25_only', label: 'BM25 Only', sub: 'Léxico k₁=1,5 · b=0,75', color: '#111820', pos: 'middle right' },
    { key: 'dense_only', label: 'Dense LSA-128d', sub: 'TF-IDF + SVD 128d', color: '#7C8A99', pos: 'bottom center' },
    { key: 'hybrid_rrf', label: 'Hybrid RRF', sub: 'BM25 + Dense (k=60)', color: '#42505F', pos: 'top center' },
    { key: 'hybrid_rrf_rerank', label: 'Hybrid + Rerank', sub: 'RRF + reranker pool 20', color: '#B91C1C', pos: 'middle left' },
  ];

  let ragData = null;
  let activeStrategy = 'all';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function renderPareto(metrics) {
    const narrow = window.innerWidth <= 520;
    const traces = STRATEGIES.map((st) => {
      const m = metrics[st.key];
      const pos = narrow && st.key === 'hybrid_rrf_rerank' ? 'bottom left' : st.pos;
      return {
        x: [m.avg_latency_ms],
        y: [m.mrr_at_10],
        type: 'scatter',
        mode: 'markers+text',
        name: st.label,
        text: [st.label],
        textposition: pos,
        textfont: { size: narrow ? 10 : 11.5, color: st.color },
        marker: {
          color: st.color,
          size: st.key === 'hybrid_rrf_rerank' ? 13 : 10,
          line: { color: '#FFFFFF', width: 1.5 },
        },
        hovertemplate:
          st.label +
          '<br>Retrieval: %{x:.2f} ms<br>MRR@10: %{y:.4f}<br>Recall@1: ' +
          PT(m.recall_at_1, 4) +
          '<extra></extra>',
      };
    });

    // Linha tracejada ligando a recuperação Dense -> RRF -> Rerank
    const seq = ['dense_only', 'hybrid_rrf', 'hybrid_rrf_rerank'].map((k) => metrics[k]);
    traces.unshift({
      x: seq.map((m) => m.avg_latency_ms),
      y: seq.map((m) => m.mrr_at_10),
      type: 'scatter',
      mode: 'lines',
      name: 'Trajetória densa → rerank',
      line: { color: '#C7D1DC', width: 1.5, dash: 'dot' },
      hoverinfo: 'skip',
      showlegend: false,
    });

    K.renderPlot('chart-pareto', traces, {
      xaxis: { title: { text: 'Latência de retrieval (ms)' }, range: [-3, 52], zeroline: false },
      yaxis: { title: { text: 'MRR@10' }, range: [0.71, 1.055], tickformat: '.2f' },
      showlegend: false,
      margin: { l: 54, r: 22, t: 16, b: 46 },
      height: 330,
    });
  }

  function renderComparison() {
    if (!ragData) return;
    const metrics = ragData.metrics;
    const list = activeStrategy === 'all' ? STRATEGIES : STRATEGIES.filter((s) => s.key === activeStrategy);

    $('tbody-metrics').innerHTML = list.map((st) => {
      const m = metrics[st.key];
      const hi = st.key === 'hybrid_rrf_rerank' ? ' class="is-highlight"' : '';
      return (
        '<tr' + hi + '>' +
          '<td><span class="strat-name">' + esc(st.label) + '</span><span class="strat-sub">' + esc(st.sub) + '</span></td>' +
          '<td class="num col-hide-sm' + (m.recall_at_1 >= 0.94 ? ' is-best' : '') + '">' + PT(m.recall_at_1, 4) + '</td>' +
          '<td class="num col-hide-sm">' + PT(m.recall_at_5, 4) + '</td>' +
          '<td class="num' + (m.mrr_at_10 >= 0.97 ? ' is-best' : '') + '">' + PT(m.mrr_at_10, 4) + '</td>' +
          '<td class="num col-hide-sm">' + PT(m.ndcg_at_5, 4) + '</td>' +
          '<td class="num col-hide-sm">' + PT(m.abstention_accuracy, 4) + '</td>' +
          '<td class="num">' + PT(m.avg_latency_ms, 2) + '</td>' +
          '<td class="num col-hide-md">' + PT(m.avg_e2e_latency_ms, 2) + '</td>' +
        '</tr>'
      );
    }).join('');

    const narrow = window.innerWidth < 540;
    const metricKeys = narrow
      ? [
          ['recall_at_1', 'R@1'],
          ['recall_at_5', 'R@5'],
          ['mrr_at_10', 'MRR@10'],
          ['ndcg_at_5', 'NDCG@5'],
          ['abstention_accuracy', 'Abst.'],
        ]
      : [
          ['recall_at_1', 'Recall@1'],
          ['recall_at_5', 'Recall@5'],
          ['mrr_at_10', 'MRR@10'],
          ['ndcg_at_5', 'NDCG@5'],
          ['abstention_accuracy', 'Abstention Acc.'],
        ];

    const traces = list.map((st) => {
      const m = metrics[st.key];
      return {
        x: metricKeys.map((k) => k[1]),
        y: metricKeys.map((k) => m[k[0]]),
        type: 'bar',
        name: st.label,
        marker: { color: st.color },
        hovertemplate: st.label + '<br>%{x}: %{y:.4f}<extra></extra>',
      };
    });

    K.renderPlot('chart-metrics', traces, {
      barmode: 'group',
      yaxis: { title: { text: 'Score (0 a 1)' }, range: [0, 1.08], tickformat: '.2f' },
      legend: { orientation: 'h', x: 0, y: narrow ? 1.24 : 1.15, yanchor: 'bottom' },
      margin: { l: narrow ? 46 : 50, r: 12, t: narrow ? 72 : 34, b: 42 },
      height: narrow ? 340 : 310,
    });
  }

  function populateCategories(papers) {
    const sel = $('sel-cat');
    const present = new Set(papers.map((p) => p.primary_category));
    const priority = ['cs.LG', 'cs.CL', 'stat.ML'];
    const ordered = [
      ...priority.filter((c) => present.has(c)),
      ...Array.from(present).filter((c) => !priority.includes(c)).sort(),
    ];
    sel.innerHTML = '<option value="all">Todas</option>' +
      ordered.map((c) => '<option value="' + esc(c) + '">' + esc(c) + '</option>').join('');
  }

  function renderCorpus() {
    if (!ragData) return;
    const papers = ragData.sample_papers || [];
    const q = ($('in-search').value || '').trim().toLowerCase();
    const cat = $('sel-cat').value;

    const filtered = papers.filter((p) => {
      if (cat !== 'all' && p.primary_category !== cat) return false;
      if (!q) return true;
      const hay = (p.title + ' ' + p.authors + ' ' + p.arxiv_id + ' ' + p.primary_category).toLowerCase();
      return hay.includes(q);
    });

    $('corpus-count').textContent = 'Exibindo ' + filtered.length + ' de ' + papers.length + ' papers da amostra';

    if (!filtered.length) {
      $('tbody-corpus').innerHTML = '<tr><td colspan="3">Nenhum paper encontrado para este filtro.</td></tr>';
      return;
    }

    $('tbody-corpus').innerHTML = filtered.map((p) =>
      '<tr>' +
        '<td>' +
          '<span class="paper-title">' + esc(p.title) + '</span>' +
          '<span class="paper-meta"><span class="paper-id">' + esc(p.arxiv_id) + '</span> · ' + esc(p.authors) + '</span>' +
        '</td>' +
        '<td class="col-hide-sm"><span class="cat-pill">' + esc(p.primary_category) + '</span></td>' +
        '<td class="num">' + K.fmt.int(p.n_chunks) + '</td>' +
      '</tr>'
    ).join('');
  }

  function init() {
    K.renderNav('rag', '..');
    K.renderFooter('..', { href: '../ab-testing/', label: 'A/B Lab' }, { href: '../lakehouse/', label: 'Lakehouse' });

    $('strategy-filter').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-strategy]');
      if (!btn) return;
      activeStrategy = btn.dataset.strategy;
      $('strategy-filter').querySelectorAll('.seg-btn').forEach((b) =>
        b.classList.toggle('is-active', b.dataset.strategy === activeStrategy)
      );
      renderComparison();
    });

    $('in-search').addEventListener('input', renderCorpus);
    $('sel-cat').addEventListener('change', renderCorpus);

    K.loadData('../data/portfolio_data.json').then((data) => {
      ragData = data.rag;
      populateCategories(ragData.sample_papers || []);
      renderPareto(ragData.metrics);
      renderComparison();
      renderCorpus();
    }).catch((err) => {
      $('tbody-metrics').innerHTML = '<tr><td colspan="8">' + esc(err.message) + '</td></tr>';
      $('tbody-corpus').innerHTML = '<tr><td colspan="3">' + esc(err.message) + '</td></tr>';
    });

    let t;
    window.addEventListener('resize', () => {
      clearTimeout(t);
      t = setTimeout(() => {
        if (ragData) {
          renderPareto(ragData.metrics);
          renderComparison();
        }
      }, 200);
    });
  }

  function boot() {
    if (!window.PortfolioKit || typeof Plotly === 'undefined') return setTimeout(boot, 40);
    init();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
