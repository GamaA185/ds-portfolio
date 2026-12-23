/* ==========================================================================
   DS Portfolio — Shared Runtime Kit (window.PortfolioKit)
   Data loader, adaptive Plotly wrapper, tabular formatters, shared nav/footer
   ========================================================================== */

(function (global) {
  'use strict';

  const REPO_URL = 'https://github.com/GamaA185/ds-portfolio';
  const dataCache = new Map();

  /* ------------------------------------------------------------------------
     Helpers
     ------------------------------------------------------------------------ */

  function isFiniteNum(v) {
    return typeof v === 'number' && Number.isFinite(v);
  }

  function cleanPrefix(rootPrefix) {
    if (!rootPrefix || rootPrefix === '.') return '.';
    return String(rootPrefix).replace(/\/+$/, '');
  }

  function cssVar(name, fallback) {
    try {
      const value = getComputedStyle(document.documentElement)
        .getPropertyValue(name)
        .trim();
      return value || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function isPlainObject(obj) {
    return obj !== null && typeof obj === 'object' && !Array.isArray(obj);
  }

  function deepMerge(target, source) {
    const out = Object.assign({}, target);
    if (!isPlainObject(source)) return out;
    Object.keys(source).forEach(function (key) {
      const srcVal = source[key];
      const tgtVal = out[key];
      if (isPlainObject(srcVal) && isPlainObject(tgtVal)) {
        out[key] = deepMerge(tgtVal, srcVal);
      } else if (srcVal !== undefined) {
        out[key] = srcVal;
      }
    });
    return out;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ------------------------------------------------------------------------
     1. Data Loader with In-Memory Cache
     ------------------------------------------------------------------------ */

  async function loadData(path) {
    const url = path || './data/portfolio_data.json';
    if (dataCache.has(url)) {
      return dataCache.get(url);
    }

    const request = fetch(url, { headers: { Accept: 'application/json' } })
      .then(function (response) {
        if (!response.ok) {
          throw new Error(
            'Não foi possível carregar ' + url + ' (HTTP ' + response.status + ').'
          );
        }
        return response.json();
      })
      .catch(function (err) {
        dataCache.delete(url);
        throw new Error(
          'Falha ao carregar os dados do estudo (' + url + '): ' + err.message
        );
      });

    dataCache.set(url, request);
    return request;
  }

  /* ------------------------------------------------------------------------
     2. Adaptive Editorial Plotly Wrapper
     ------------------------------------------------------------------------ */

  function renderPlot(elId, traces, layoutOverrides, themeOpts) {
    const el = typeof elId === 'string' ? document.getElementById(elId) : elId;
    if (!el) {
      return Promise.resolve(null);
    }
    if (typeof global.Plotly === 'undefined') {
      el.innerHTML =
        '<p class="callout">Plotly não carregado. Verifique a conexão para visualizar o gráfico.</p>';
      return Promise.resolve(null);
    }

    const opts = themeOpts || {};
    const ink = opts.ink || cssVar('--ink', '#141413');
    const inkMuted = opts.inkMuted || cssVar('--ink-muted', '#5A5852');
    const border = opts.border || cssVar('--border', '#E4E1D9');
    const borderStrong = opts.borderStrong || cssVar('--border-strong', '#CCC7BC');
    const surface = opts.surface || cssVar('--surface', '#FFFFFF');
    const fontSans =
      opts.fontSans || "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif";
    const fontMono =
      opts.fontMono || "'JetBrains Mono', ui-monospace, monospace";

    const axisDefaults = {
      gridcolor: border,
      gridwidth: 1,
      linecolor: borderStrong,
      linewidth: 1,
      zerolinecolor: borderStrong,
      zerolinewidth: 1,
      tickfont: { family: fontMono, size: 11, color: inkMuted },
      title: { font: { family: fontSans, size: 12, color: inkMuted }, standoff: 10 },
      automargin: true
    };

    const baseLayout = {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: fontSans, size: 12, color: ink },
      margin: { t: 28, r: 20, b: 44, l: 56 },
      hovermode: 'closest',
      hoverlabel: {
        bgcolor: surface,
        bordercolor: borderStrong,
        font: { family: fontMono, size: 11.5, color: ink }
      },
      legend: {
        orientation: 'h',
        yanchor: 'bottom',
        y: 1.02,
        xanchor: 'left',
        x: 0,
        bgcolor: 'rgba(0,0,0,0)',
        font: { family: fontSans, size: 11.5, color: inkMuted }
      },
      xaxis: deepMerge({}, axisDefaults),
      yaxis: deepMerge({}, axisDefaults)
    };

    const overrides = layoutOverrides || {};
    if (overrides.yaxis2) {
      baseLayout.yaxis2 = deepMerge({}, axisDefaults);
    }
    if (overrides.xaxis2) {
      baseLayout.xaxis2 = deepMerge({}, axisDefaults);
    }

    const mergedLayout = deepMerge(baseLayout, overrides);
    const config = {
      displayModeBar: false,
      responsive: true
    };

    return global.Plotly.react(el, traces || [], mergedLayout, config);
  }

  /* ------------------------------------------------------------------------
     3. Tabular Formatters
     ------------------------------------------------------------------------ */

  const fmt = {
    usd: function (v) {
      if (!isFiniteNum(v)) return '—';
      const absVal = Math.abs(v);
      const body = absVal.toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      });
      return (v < 0 ? '-$' : '$') + body;
    },

    signedUsd: function (v) {
      if (!isFiniteNum(v)) return '—';
      const absVal = Math.abs(v);
      const body = absVal.toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      });
      if (v > 0) return '+$' + body;
      if (v < 0) return '-$' + body;
      return '$' + body;
    },

    num: function (v, d) {
      if (!isFiniteNum(v)) return '—';
      const decimals = typeof d === 'number' ? d : 2;
      return v.toLocaleString('pt-BR', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
      });
    },

    int: function (v) {
      if (!isFiniteNum(v)) return '—';
      return Math.round(v).toLocaleString('pt-BR');
    },

    pct: function (v, d) {
      if (!isFiniteNum(v)) return '—';
      const decimals = typeof d === 'number' ? d : 2;
      return fmt.num(v, decimals) + '%';
    },

    pp: function (v, d) {
      if (!isFiniteNum(v)) return '—';
      const decimals = typeof d === 'number' ? d : 2;
      return fmt.num(v, decimals) + ' p.p.';
    }
  };

  /* ------------------------------------------------------------------------
     4. Shared Sticky Navigation Bar
     ------------------------------------------------------------------------ */

  function renderNav(activeKey, rootPrefix) {
    const mount = document.getElementById('site-nav');
    if (!mount) return;

    const base = cleanPrefix(rootPrefix);
    const items = [
      { key: 'churn', label: '01 Churn', href: base + '/churn/' },
      { key: 'macro', label: '02 Macro', href: base + '/macro/' },
      { key: 'ab', label: '03 A/B Lab', href: base + '/ab-testing/' },
      { key: 'rag', label: '04 RAG Eval', href: base + '/rag-eval/' },
      { key: 'lakehouse', label: '05 Lakehouse', href: base + '/lakehouse/' }
    ];

    const linksHtml = items
      .map(function (item) {
        const isActive = item.key === activeKey;
        return (
          '<a class="nav-link' +
          (isActive ? ' is-active' : '') +
          '" href="' +
          escapeHtml(item.href) +
          '"' +
          (isActive ? ' aria-current="page"' : '') +
          '>' +
          escapeHtml(item.label) +
          '</a>'
        );
      })
      .join('');

    const brandActive = activeKey === 'home' ? ' aria-current="page"' : '';

    mount.innerHTML =
      '<div class="container nav-inner">' +
      '<a class="nav-brand" href="' +
      escapeHtml(base + '/') +
      '"' +
      brandActive +
      '>Andrew Gama</a>' +
      '<nav class="nav-links" aria-label="Estudos de caso">' +
      linksHtml +
      '</nav>' +
      '<a class="nav-ext" href="' +
      REPO_URL +
      '" target="_blank" rel="noopener noreferrer">GitHub &#8599;</a>' +
      '</div>';
  }

  /* ------------------------------------------------------------------------
     5. Shared Editorial Footer
     ------------------------------------------------------------------------ */

  function renderFooter(rootPrefix, prevObj, nextObj) {
    const mount = document.getElementById('site-footer');
    if (!mount) return;

    const base = cleanPrefix(rootPrefix);
    let pagerHtml = '';

    if (prevObj || nextObj) {
      const prevLabel = prevObj ? prevObj.label || prevObj.title || 'Anterior' : '';
      const nextLabel = nextObj ? nextObj.label || nextObj.title || 'Próximo' : '';

      const leftSlot = prevObj
        ? '<a class="footer-pager-link" href="' +
          escapeHtml(prevObj.href) +
          '">' +
          '<span class="footer-pager-dir">&#8592; Estudo anterior</span>' +
          '<span class="footer-pager-title">' +
          escapeHtml(prevLabel) +
          '</span></a>'
        : '<div></div>';

      const rightSlot = nextObj
        ? '<a class="footer-pager-link is-next" href="' +
          escapeHtml(nextObj.href) +
          '">' +
          '<span class="footer-pager-dir">Próximo estudo &#8594;</span>' +
          '<span class="footer-pager-title">' +
          escapeHtml(nextLabel) +
          '</span></a>'
        : '<div></div>';

      pagerHtml =
        '<div class="footer-pager" aria-label="Navegação entre estudos">' +
        leftSlot +
        rightSlot +
        '</div>';
    }

    mount.innerHTML =
      '<div class="container">' +
      pagerHtml +
      '<div class="footer-meta">' +
      '<span>Andrew Gama &middot; MIT License &middot; Dados públicos reais &amp; Monte Carlo</span>' +
      '<div class="footer-meta-links">' +
      '<a href="' +
      escapeHtml(base + '/') +
      '">Índice</a>' +
      '<a href="' +
      REPO_URL +
      '" target="_blank" rel="noopener noreferrer">GitHub &#8599;</a>' +
      '</div>' +
      '</div>' +
      '</div>';
  }

  global.PortfolioKit = {
    loadData: loadData,
    renderPlot: renderPlot,
    fmt: fmt,
    renderNav: renderNav,
    renderFooter: renderFooter
  };
})(window);
