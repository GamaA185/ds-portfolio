/* ==========================================================================
   boletim-estrutural — Utilitários, Barra Horizontal com Ícones SVG e Plotly
   ========================================================================== */

(function () {
  const _cache = new Map();

  const ICONS = {
    home: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/></svg>',
    churn: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19h16"/><path d="M7 15V9"/><path d="M12 15V5"/><path d="M17 15v-3"/></svg>',
    macro: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 17 9 11l4 4 8-8"/><path d="M15 7h6v6"/></svg>',
    ab: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3v6l-5 9a2 2 0 0 0 1.7 3h12.6a2 2 0 0 0 1.7-3l-5-9V3"/><path d="M8 3h8"/><path d="M6.5 15h11"/></svg>',
    rag: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    lakehouse: '<svg viewBox="0 0 24 24" aria-hidden="true"><ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>',
    github: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6"/><path d="M10 14 20 4"/><path d="M19 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h6"/></svg>',
  };

  const NAV_ITEMS = [
    { key: 'home', label: 'Panorama', path: '/', icon: ICONS.home },
    { key: 'churn', label: 'Churn', path: '/churn/', icon: ICONS.churn },
    { key: 'macro', label: 'Macro BR', path: '/macro/', icon: ICONS.macro },
    { key: 'ab', label: 'A/B Lab', path: '/ab-testing/', icon: ICONS.ab },
    { key: 'rag', label: 'RAG Eval', path: '/rag-eval/', icon: ICONS.rag },
    { key: 'lakehouse', label: 'Lakehouse', path: '/lakehouse/', icon: ICONS.lakehouse },
  ];

  async function loadData(path) {
    if (_cache.has(path)) return _cache.get(path);
    const resp = await fetch(path);
    if (!resp.ok) throw new Error(`Falha ao carregar ${path} (HTTP ${resp.status})`);
    const json = await resp.json();
    _cache.set(path, json);
    return json;
  }

  function renderNav(activeKey, rootPrefix) {
    const host = document.getElementById('site-nav');
    if (!host) return;
    const base = (rootPrefix || '.').replace(/\/+$/, '');
    const tabsHtml = NAV_ITEMS.map((item) => {
      const href = item.path === '/' ? `${base}/` : `${base}${item.path}`;
      const isAct = item.key === activeKey;
      return `<a class="nav-tab${isAct ? ' is-active' : ''}" href="${href}"${
        isAct ? ' aria-current="page"' : ''
      }>${item.icon}<span>${item.label}</span></a>`;
    }).join('');

    host.innerHTML = `
      <div class="container nav-inner">
        <a class="nav-brand" href="${base}/">
          <span class="nav-mark" aria-hidden="true">AG</span>
          <span>Andrew Gama</span>
        </a>
        <nav class="nav-tabs" aria-label="Navegação principal">${tabsHtml}</nav>
        <div class="nav-right">
          <a class="nav-ext" href="https://github.com/GamaA185/ds-portfolio" target="_blank" rel="noopener noreferrer">
            ${ICONS.github}
            <span>GitHub</span>
          </a>
        </div>
      </div>
    `;
  }

  function renderFooter(rootPrefix, prevObj, nextObj) {
    const host = document.getElementById('site-footer');
    if (!host) return;
    const base = (rootPrefix || '.').replace(/\/+$/, '');
    const navLinks = [];
    if (prevObj) navLinks.push(`<a class="inline-link" href="${prevObj.href}">← ${prevObj.label}</a>`);
    if (nextObj) navLinks.push(`<a class="inline-link" href="${nextObj.href}">${nextObj.label} →</a>`);
    navLinks.push(`<a href="${base}/">Panorama</a>`);
    navLinks.push(
      '<a href="https://github.com/GamaA185/ds-portfolio" target="_blank" rel="noopener noreferrer">Repositório MIT</a>'
    );

    host.innerHTML = `
      <div class="container footer-inner">
        <span>Andrew Gama · GamaA185 · Dados públicos reais e simulações determinísticas</span>
        <div class="footer-links">${navLinks.join('')}</div>
      </div>
    `;
  }

  function renderPlot(elId, traces, layoutOverrides) {
    const el = document.getElementById(elId);
    if (!el || typeof Plotly === 'undefined') return;
    const isNarrow = window.innerWidth <= 520;
    const baseLayout = {
      margin: { l: isNarrow ? 48 : 56, r: 16, t: 14, b: isNarrow ? 40 : 44 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: 'IBM Plex Sans, sans-serif', color: '#111820', size: isNarrow ? 11 : 12 },
      hoverlabel: { bgcolor: '#111820', bordercolor: '#111820', font: { color: '#FFFFFF', size: 12 } },
      xaxis: {
        showgrid: false,
        linecolor: '#C7D1DC',
        tickcolor: '#C7D1DC',
        nticks: isNarrow ? 4 : undefined,
      },
      yaxis: {
        gridcolor: '#E3E9EF',
        zerolinecolor: '#C7D1DC',
      },
    };
    const merged = Object.assign({}, baseLayout, layoutOverrides || {});
    if (layoutOverrides && layoutOverrides.xaxis) {
      merged.xaxis = Object.assign({}, baseLayout.xaxis, layoutOverrides.xaxis);
      if (isNarrow && !layoutOverrides.xaxis.nticks) merged.xaxis.nticks = 4;
    }
    if (layoutOverrides && layoutOverrides.yaxis) {
      merged.yaxis = Object.assign({}, baseLayout.yaxis, layoutOverrides.yaxis);
    }
    if (layoutOverrides && layoutOverrides.margin) {
      merged.margin = Object.assign({}, baseLayout.margin, layoutOverrides.margin);
    }
    Plotly.react(el, traces, merged, { displayModeBar: false, responsive: true });
  }

  const fmt = {
    usd(v) {
      return '$' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },
    signedUsd(v) {
      const sign = v >= 0 ? '+' : '-';
      return sign + fmt.usd(Math.abs(v));
    },
    pct(v, d = 2) {
      return Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }) + '%';
    },
    pp(v, d = 2) {
      return Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }) + ' p.p.';
    },
    int(v) {
      return Math.round(Number(v)).toLocaleString('pt-BR');
    },
    num(v, d = 4) {
      return Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
    },
  };

  window.PortfolioKit = { loadData, renderNav, renderFooter, renderPlot, fmt };
})();
