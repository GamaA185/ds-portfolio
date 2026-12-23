/* ==========================================================================
   Andrew Gama (GamaA185) — Interactive DS Portfolio Application Logic
   Zero build step · Pure Vanilla JS + Plotly.js CDN
   ========================================================================== */

(() => {
  "use strict";

  const DATA_URL = "./data/portfolio_data.json";
  const THEME_KEY = "ds-portfolio-theme";

  const state = {
    data: null,
    activeTab: "churn",
    churnModel: "logreg_baseline",
    macroBand: "seasonal_lag12",
    renderedTabs: new Set(),
  };

  /* -------------------- Formatting Helpers -------------------- */
  const fmtUSD = (val) => {
    const sign = val < 0 ? "-" : "";
    return `${sign}$${Math.abs(val).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  };

  const fmtInt = (val) => Math.round(val).toLocaleString("pt-BR");

  const escapeHtml = (str) =>
    String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  /* -------------------- Plotly Theme Helper -------------------- */
  function getThemePalette() {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    return isLight
      ? {
          paper: "rgba(0,0,0,0)",
          plot: "rgba(0,0,0,0)",
          text: "#0f172a",
          muted: "#475569",
          grid: "rgba(15, 23, 42, 0.1)",
          zero: "rgba(15, 23, 42, 0.22)",
          cyan: "#0284c7",
          indigo: "#4f46e5",
          green: "#059669",
          amber: "#d97706",
          rose: "#e11d48",
          violet: "#7c3aed",
          slate: "#64748b",
          bandFill: "rgba(2, 132, 199, 0.14)",
          bandFillAlt: "rgba(79, 70, 229, 0.15)",
        }
      : {
          paper: "rgba(0,0,0,0)",
          plot: "rgba(0,0,0,0)",
          text: "#f1f5f9",
          muted: "#94a3b8",
          grid: "rgba(148, 163, 184, 0.14)",
          zero: "rgba(148, 163, 184, 0.28)",
          cyan: "#38bdf8",
          indigo: "#818cf8",
          green: "#34d399",
          amber: "#fbbf24",
          rose: "#fb7185",
          violet: "#a78bfa",
          slate: "#94a3b8",
          bandFill: "rgba(56, 189, 248, 0.16)",
          bandFillAlt: "rgba(129, 140, 248, 0.18)",
        };
  }

  function baseLayout(overrides = {}) {
    const p = getThemePalette();
    return {
      paper_bgcolor: p.paper,
      plot_bgcolor: p.plot,
      font: { family: "Inter, sans-serif", color: p.text, size: 12 },
      margin: { t: 20, r: 20, b: 46, l: 56 },
      xaxis: {
        gridcolor: p.grid,
        zerolinecolor: p.zero,
        tickfont: { color: p.muted },
        titlefont: { color: p.muted },
      },
      yaxis: {
        gridcolor: p.grid,
        zerolinecolor: p.zero,
        tickfont: { color: p.muted },
        titlefont: { color: p.muted },
      },
      legend: {
        orientation: "h",
        y: -0.22,
        x: 0,
        font: { color: p.text, size: 11 },
      },
      hoverlabel: {
        bgcolor: document.documentElement.getAttribute("data-theme") === "light" ? "#0f172a" : "#1e293b",
        font: { color: "#f8fafc", family: "Inter, sans-serif", size: 12 },
      },
      ...overrides,
    };
  }

  const PLOT_CFG = { responsive: true, displayModeBar: false };

  /* -------------------- Theme Toggle -------------------- */
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* ignore storage restrictions */
    }
    const icon = document.getElementById("theme-icon");
    const label = document.getElementById("theme-label");
    if (icon && label) {
      if (theme === "light") {
        icon.textContent = "🌙";
        label.textContent = "Escuro";
      } else {
        icon.textContent = "☀️";
        label.textContent = "Claro";
      }
    }
    if (state.data) {
      rerenderActiveTab(true);
    }
  }

  function initTheme() {
    let saved = "dark";
    try {
      saved = localStorage.getItem(THEME_KEY) || "dark";
    } catch {
      saved = "dark";
    }
    applyTheme(saved === "light" ? "light" : "dark");

    const toggle = document.getElementById("theme-toggle");
    if (toggle) {
      toggle.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme");
        applyTheme(current === "light" ? "dark" : "light");
      });
    }
  }

  /* -------------------- Tab Switching -------------------- */
  function activateTab(tabId, updateHash = true) {
    const valid = ["churn", "macro", "ab", "rag", "lakehouse"];
    if (!valid.includes(tabId)) return;
    state.activeTab = tabId;

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const isSelected = btn.dataset.tab === tabId;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-selected", String(isSelected));
    });

    document.querySelectorAll(".tab-panel").forEach((panel) => {
      const show = panel.id === `panel-${tabId}`;
      panel.classList.toggle("active", show);
      panel.hidden = !show;
    });

    if (updateHash && window.location.hash !== `#${tabId}`) {
      history.replaceState(null, "", `#${tabId}`);
    }

    if (state.data) {
      rerenderActiveTab(false);
    }
  }

  function rerenderActiveTab(force) {
    const tab = state.activeTab;
    if (tab === "churn") {
      renderChurnStatic();
      updateChurnSimulation();
    } else if (tab === "macro") {
      renderMacro(force);
    } else if (tab === "ab") {
      updateAbCalculator();
      updateCuped();
      renderAbBenchmarks(force);
    } else if (tab === "rag") {
      renderRag(force);
    } else if (tab === "lakehouse") {
      renderLakehouse(force);
    }
    state.renderedTabs.add(tab);

    // Ensure Plotly adjusts cleanly after becoming visible
    requestAnimationFrame(() => {
      document.querySelectorAll(`#panel-${tab} .js-plotly-plot`).forEach((el) => {
        if (window.Plotly) window.Plotly.Plots.resize(el);
      });
    });
  }

  /* ==========================================================================
     TAB 1: CHURN & LUCRO ESPERADO (EXACT FORMULA OVER 1,409 HELD-OUT CUSTOMERS)
     ========================================================================== */
  function getChurnEcon() {
    return {
      horizonMonths: state.data.churn.economics_defaults.horizon_months || 12,
      grossMargin: Number(document.getElementById("ctrl-margin").value) / 100,
      saveRate: Number(document.getElementById("ctrl-save").value) / 100,
      loyalTakeRate: Number(document.getElementById("ctrl-loyal").value) / 100,
      offerDiscountPct: Number(document.getElementById("ctrl-discount").value) / 100,
      offerMonths: Number(document.getElementById("ctrl-months").value),
      contactCost: Number(document.getElementById("ctrl-contact").value),
      maxContactRate: Number(document.getElementById("ctrl-cap").value) / 100,
    };
  }

  function evaluateChurnMask(yTrue, charges, mask, econ) {
    let profit = 0;
    let cost = 0;
    let targeted = 0;
    let tp = 0;
    let positives = 0;

    for (let i = 0; i < yTrue.length; i++) {
      const y = yTrue[i];
      if (y === 1) positives++;
      if (!mask[i]) continue;
      targeted++;
      if (y === 1) tp++;

      const vRisk = charges[i] * econ.horizonMonths * econ.grossMargin;
      const cOffer = charges[i] * econ.offerDiscountPct * econ.offerMonths;

      const custProfit =
        y === 1
          ? econ.saveRate * (vRisk - cOffer) - econ.contactCost
          : -econ.loyalTakeRate * cOffer - econ.contactCost;
      const custCost =
        econ.contactCost + (y === 1 ? econ.saveRate : econ.loyalTakeRate) * cOffer;

      profit += custProfit;
      cost += custCost;
    }

    return {
      realizedProfit: profit,
      campaignCost: cost,
      roiPct: cost > 0 ? (profit / cost) * 100 : 0,
      targeted,
      targetRatePct: (targeted / yTrue.length) * 100,
      precision: targeted > 0 ? tp / targeted : 0,
      recall: positives > 0 ? tp / positives : 0,
    };
  }

  function updateChurnSimulation() {
    if (!state.data) return;
    const econ = getChurnEcon();

    document.getElementById("val-margin").textContent = `${Math.round(econ.grossMargin * 100)}%`;
    document.getElementById("val-save").textContent = `${Math.round(econ.saveRate * 100)}%`;
    document.getElementById("val-loyal").textContent = `${Math.round(econ.loyalTakeRate * 100)}%`;
    document.getElementById("val-discount").textContent = `${Math.round(econ.offerDiscountPct * 100)}%`;
    document.getElementById("val-months").textContent =
      `${econ.offerMonths} ${econ.offerMonths === 1 ? "mês" : "meses"}`;
    document.getElementById("val-contact").textContent = `$${econ.contactCost.toFixed(2)}`;
    document.getElementById("val-cap").textContent = `${Math.round(econ.maxContactRate * 100)}%`;

    const testSet = state.data.churn.test_set;
    const probs =
      state.churnModel === "logreg_baseline" ? testSet.prob_logreg : testSet.prob_lgbm;
    const charges = testSet.monthly_charges;
    const yTrue = testSet.y_true;
    const n = testSet.n;

    // Expected profit E[Pi_i] for each customer
    const ev = new Float64Array(n);
    const positiveIdx = [];
    for (let i = 0; i < n; i++) {
      const vRisk = charges[i] * econ.horizonMonths * econ.grossMargin;
      const cOffer = charges[i] * econ.offerDiscountPct * econ.offerMonths;
      const e =
        probs[i] * econ.saveRate * (vRisk - cOffer) -
        (1 - probs[i]) * econ.loyalTakeRate * cOffer -
        econ.contactCost;
      ev[i] = e;
      if (e > 0) positiveIdx.push(i);
    }

    // Policy 1: Naive p >= 0.50
    const naiveMask = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      if (probs[i] >= 0.5) naiveMask[i] = 1;
    }

    // Policy 2: Validation-tuned uniform threshold from metrics.json
    const uniformTh =
      state.data.churn.models[state.churnModel].policies.optimal_uniform_threshold.threshold;
    const uniformMask = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      if (probs[i] >= uniformTh) uniformMask[i] = 1;
    }

    // Policy 3: Expected Profit E[Pi] > 0 subject to capacity
    positiveIdx.sort((a, b) => ev[b] - ev[a]);
    const maxContacts = Math.max(0, Math.floor(n * econ.maxContactRate));
    const evMask = new Uint8Array(n);
    for (let j = 0; j < Math.min(positiveIdx.length, maxContacts); j++) {
      evMask[positiveIdx[j]] = 1;
    }

    const naiveRes = evaluateChurnMask(yTrue, charges, naiveMask, econ);
    const uniformRes = evaluateChurnMask(yTrue, charges, uniformMask, econ);
    const evRes = evaluateChurnMask(yTrue, charges, evMask, econ);

    const gain = evRes.realizedProfit - naiveRes.realizedProfit;
    const gainPct =
      Math.abs(naiveRes.realizedProfit) > 1e-6
        ? (gain / Math.abs(naiveRes.realizedProfit)) * 100
        : 0;

    const profitEl = document.getElementById("churn-kpi-profit");
    profitEl.textContent = fmtUSD(evRes.realizedProfit);
    profitEl.className = `metric-val ${evRes.realizedProfit >= 0 ? "accent-green" : "accent-rose"}`;
    document.getElementById("churn-kpi-cost").textContent =
      `Custo campanha: ${fmtUSD(evRes.campaignCost)}`;

    const gainEl = document.getElementById("churn-kpi-gain");
    gainEl.textContent = `${gain >= 0 ? "+" : ""}${fmtUSD(gain)}`;
    gainEl.className = `metric-val ${gain >= 0 ? "accent-cyan" : "accent-rose"}`;
    document.getElementById("churn-kpi-gain-pct").textContent =
      `${gain >= 0 ? "+" : ""}${gainPct.toFixed(2)}% vs. Ingênua (${fmtUSD(naiveRes.realizedProfit)})`;

    document.getElementById("churn-kpi-roi").textContent = `${evRes.roiPct.toFixed(2)}%`;
    document.getElementById("churn-kpi-pr").textContent =
      `Precisão ${(evRes.precision * 100).toFixed(1)}% · Recall ${(evRes.recall * 100).toFixed(1)}%`;

    document.getElementById("churn-kpi-targeted").textContent =
      `${fmtInt(evRes.targeted)} (${evRes.targetRatePct.toFixed(2)}%)`;
    document.getElementById("churn-kpi-rate").textContent =
      `${fmtInt(positiveIdx.length)} clientes têm E[Π] > 0`;

    // Policy Comparison Bar Chart
    if (!window.Plotly) return;
    const pal = getThemePalette();
    const policyNames = [
      "Corte Ingênuo (p ≥ 0.50)",
      `Threshold Ótimo (p ≥ ${uniformTh.toFixed(2)})`,
      "Política E[Lucro] > 0",
    ];
    window.Plotly.react(
      "chart-churn-policies",
      [
        {
          type: "bar",
          name: "Lucro Realizado ($)",
          x: policyNames,
          y: [
            Number(naiveRes.realizedProfit.toFixed(2)),
            Number(uniformRes.realizedProfit.toFixed(2)),
            Number(evRes.realizedProfit.toFixed(2)),
          ],
          marker: { color: [pal.slate, pal.indigo, pal.green] },
          text: [
            fmtUSD(naiveRes.realizedProfit),
            fmtUSD(uniformRes.realizedProfit),
            fmtUSD(evRes.realizedProfit),
          ],
          textposition: "outside",
        },
        {
          type: "bar",
          name: "Custo da Campanha ($)",
          x: policyNames,
          y: [
            Number(naiveRes.campaignCost.toFixed(2)),
            Number(uniformRes.campaignCost.toFixed(2)),
            Number(evRes.campaignCost.toFixed(2)),
          ],
          marker: { color: pal.amber, opacity: 0.72 },
        },
      ],
      baseLayout({
        barmode: "group",
        yaxis: { title: "USD ($)", gridcolor: pal.grid, zerolinecolor: pal.zero },
        margin: { t: 28, r: 16, b: 64, l: 64 },
      }),
      PLOT_CFG
    );

    // Cumulative Profit Curve: Rank by E[Lucro] vs Rank by P(Churn)
    const idxAll = Array.from({ length: n }, (_, i) => i);
    const orderEv = [...idxAll].sort((a, b) => ev[b] - ev[a]);
    const orderProb = [...idxAll].sort((a, b) => probs[b] - probs[a]);

    // Precompute per-customer realized profit
    const perCustRealized = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const vRisk = charges[i] * econ.horizonMonths * econ.grossMargin;
      const cOffer = charges[i] * econ.offerDiscountPct * econ.offerMonths;
      perCustRealized[i] =
        yTrue[i] === 1
          ? econ.saveRate * (vRisk - cOffer) - econ.contactCost
          : -econ.loyalTakeRate * cOffer - econ.contactCost;
    }

    const cumEv = new Float64Array(n + 1);
    const cumProb = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) {
      cumEv[i + 1] = cumEv[i] + perCustRealized[orderEv[i]];
      cumProb[i + 1] = cumProb[i] + perCustRealized[orderProb[i]];
    }

    const xs = [];
    const ysEv = [];
    const ysProb = [];
    for (let step = 0; step <= 40; step++) {
      const frac = step / 40;
      const k = Math.round(frac * n);
      xs.push(Number((frac * 100).toFixed(1)));
      ysEv.push(Number(cumEv[k].toFixed(2)));
      ysProb.push(Number(cumProb[k].toFixed(2)));
    }

    window.Plotly.react(
      "chart-churn-curve",
      [
        {
          type: "scatter",
          mode: "lines",
          name: "Ranking por E[Lucro]",
          x: xs,
          y: ysEv,
          line: { color: pal.green, width: 3 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "Ranking por P(Churn)",
          x: xs,
          y: ysProb,
          line: { color: pal.cyan, width: 2.2, dash: "dot" },
        },
        {
          type: "scatter",
          mode: "markers",
          name: "Política Atual (E[Π] > 0)",
          x: [Number(evRes.targetRatePct.toFixed(2))],
          y: [Number(evRes.realizedProfit.toFixed(2))],
          marker: { color: pal.amber, size: 11, line: { color: "#ffffff", width: 1.5 } },
        },
      ],
      baseLayout({
        xaxis: { title: "% da Base Acionada", gridcolor: pal.grid, range: [0, 100] },
        yaxis: { title: "Lucro Acumulado ($)", gridcolor: pal.grid, zerolinecolor: pal.zero },
        margin: { t: 20, r: 16, b: 60, l: 64 },
      }),
      PLOT_CFG
    );
  }

  function renderChurnStatic() {
    if (!state.data || !window.Plotly) return;
    const pal = getThemePalette();

    // Global SHAP Top 12
    const shap = [...state.data.churn.shap_top12].reverse();
    window.Plotly.react(
      "chart-churn-shap",
      [
        {
          type: "bar",
          orientation: "h",
          x: shap.map((d) => d.mean_abs_shap),
          y: shap.map((d) => d.feature),
          marker: { color: pal.indigo },
          hovertemplate: "%{y}: %{x:.4f}<extra></extra>",
        },
      ],
      baseLayout({
        xaxis: { title: "Mean |SHAP value| (log-odds)", gridcolor: pal.grid },
        yaxis: { automargin: true, gridcolor: "transparent" },
        margin: { t: 16, r: 20, b: 48, l: 155 },
        showlegend: false,
      }),
      PLOT_CFG
    );

    // Calibration Reliability Diagram
    const calMap = state.data.churn.calibration_bins;
    const traces = [
      {
        type: "scatter",
        mode: "lines",
        name: "Calibração Ideal (y = x)",
        x: [0, 1],
        y: [0, 1],
        line: { color: pal.slate, dash: "dash", width: 1.5 },
      },
    ];
    const colors = [pal.cyan, pal.green];
    Object.entries(calMap).forEach(([modelName, bins], idx) => {
      traces.push({
        type: "scatter",
        mode: "lines+markers",
        name: modelName,
        x: bins.map((b) => b.mean_predicted_prob),
        y: bins.map((b) => b.fraction_of_positives),
        line: { color: colors[idx % colors.length], width: 2.5 },
        marker: { size: 7 },
      });
    });

    window.Plotly.react(
      "chart-churn-cal",
      traces,
      baseLayout({
        xaxis: { title: "Probabilidade Prevista Média", range: [0, 1], gridcolor: pal.grid },
        yaxis: { title: "Fração Observada de Churn", range: [0, 1], gridcolor: pal.grid },
        margin: { t: 16, r: 16, b: 64, l: 56 },
      }),
      PLOT_CFG
    );
  }

  /* ==========================================================================
     TAB 2: BRAZIL MACRO NOWCAST (IPCA BCB SGS)
     ========================================================================== */
  function renderMacro() {
    if (!state.data) return;
    const macro = state.data.macro;
    const lf = macro.latest_forecast;
    const pal = getThemePalette();

    document.getElementById("macro-kpi-point").textContent = `${lf.point_forecast_pct.toFixed(2)}%`;
    const sign = lf.delta_vs_last_month_pp >= 0 ? "+" : "";
    document.getElementById("macro-kpi-delta").textContent =
      `${sign}${lf.delta_vs_last_month_pp.toFixed(2)} p.p. vs. ${lf.last_observed_date} (${lf.last_observed_ipca_pct.toFixed(2)}%)`;

    document.getElementById("macro-kpi-c80").textContent =
      `[${lf.conformal_80.lower_pct.toFixed(2)}%, ${lf.conformal_80.upper_pct.toFixed(2)}%]`;
    document.getElementById("macro-kpi-c80-hw").textContent =
      `meia-largura ±${lf.conformal_80.half_width_pp.toFixed(2)} p.p.`;

    document.getElementById("macro-kpi-c90").textContent =
      `[${lf.conformal_90.lower_pct.toFixed(2)}%, ${lf.conformal_90.upper_pct.toFixed(2)}%]`;
    document.getElementById("macro-kpi-c90-hw").textContent =
      `calibrado em ${lf.calibration_residuals_count} resíduos OOS`;

    const champStats = macro.models[macro.champion_model];
    document.getElementById("macro-kpi-champ").textContent = "Sazonal (t-12)";
    document.getElementById("macro-kpi-champ-mae").textContent =
      `MAE ${champStats.mae.toFixed(4)} p.p. · DirAcc ${(champStats.directional_accuracy * 100).toFixed(1)}%`;

    const series = macro.backtest_series;
    const dates = series.map((r) => r.ref_date);
    const bandKey = state.macroBand;
    const lowerKey = `lower80_${bandKey}`;
    const upperKey = `upper80_${bandKey}`;
    const bandLabel =
      bandKey === "seasonal_lag12"
        ? "Banda Conformal 80% (Sazonal t-12)"
        : "Banda Conformal 80% (RidgeCV)";

    if (window.Plotly) {
      const traces = [
        {
          type: "scatter",
          mode: "lines",
          name: bandLabel,
          x: [...dates, ...[...dates].reverse()],
          y: [
            ...series.map((r) => r[upperKey]),
            ...[...series].reverse().map((r) => r[lowerKey]),
          ],
          fill: "toself",
          fillcolor: bandKey === "seasonal_lag12" ? pal.bandFill : pal.bandFillAlt,
          line: { color: "transparent" },
          hoverinfo: "skip",
        },
        {
          type: "scatter",
          mode: "lines+markers",
          name: "IPCA Realizado (%)",
          x: dates,
          y: series.map((r) => r.target_ipca),
          line: { color: pal.text, width: 2.8 },
          marker: { size: 5 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "Sazonal (t-12) — Campeão",
          x: dates,
          y: series.map((r) => r.pred_seasonal_lag12),
          line: { color: pal.cyan, width: 2.2 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "RidgeCV",
          x: dates,
          y: series.map((r) => r.pred_ridge),
          line: { color: pal.indigo, width: 2, dash: "dot" },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "LightGBM",
          x: dates,
          y: series.map((r) => r.pred_lightgbm),
          line: { color: pal.amber, width: 1.8, dash: "dash" },
        },
        {
          type: "scatter",
          mode: "markers",
          name: `Nowcast ${lf.forecast_target_date} (${lf.point_forecast_pct.toFixed(2)}%)`,
          x: [lf.forecast_target_date],
          y: [lf.point_forecast_pct],
          error_y: {
            type: "data",
            array: [lf.conformal_80.half_width_pp],
            color: pal.green,
            thickness: 2,
            width: 6,
          },
          marker: { color: pal.green, size: 11, symbol: "diamond" },
        },
      ];

      window.Plotly.react(
        "chart-macro-wf",
        traces,
        baseLayout({
          xaxis: { title: "Mês de Referência", gridcolor: pal.grid },
          yaxis: { title: "IPCA Mensal (%)", gridcolor: pal.grid, zerolinecolor: pal.zero },
          margin: { t: 18, r: 20, b: 68, l: 58 },
        }),
        PLOT_CFG
      );
    }

    const names = {
      seasonal_lag12: "Baseline: Sazonal (IPCA t-12)",
      ridge: "RidgeCV (Macro + Sazonalidade)",
      lightgbm: "LightGBM Regressor",
      persistence_lag1: "Baseline: Persistência (t-1)",
    };

    const sorted = Object.entries(macro.models).sort((a, b) => a[1].mae - b[1].mae);
    const tbody = document.getElementById("macro-table-body");
    tbody.innerHTML = sorted
      .map(([key, m]) => {
        const isChamp = key === macro.champion_model;
        const badge = isChamp ? ` <span class="badge-inline badge-pass">Campeão</span>` : "";
        return `
          <tr>
            <td><strong>${escapeHtml(names[key] || key)}</strong>${badge}</td>
            <td class="mono">${m.mae.toFixed(4)}</td>
            <td class="mono">${m.rmse.toFixed(4)}</td>
            <td class="mono">${(m.directional_accuracy * 100).toFixed(2)}%</td>
            <td class="mono">${(m.coverage_80 * 100).toFixed(2)}%</td>
            <td class="mono">${m.avg_width_80.toFixed(4)} p.p.</td>
            <td class="mono">${(m.coverage_90 * 100).toFixed(2)}%</td>
            <td class="mono">${m.avg_width_90.toFixed(4)} p.p.</td>
          </tr>
        `;
      })
      .join("");
  }

  /* ==========================================================================
     TAB 3: A/B TESTING LAB & CUPED (CLIENT-SIDE CALCULATOR + MONTE CARLO)
     ========================================================================== */
  // Abramowitz & Stegun 7.1.26 erf approximation (max error < 1.5e-7)
  function erf(x) {
    const sign = x < 0 ? -1 : 1;
    const ax = Math.abs(x);
    const t = 1 / (1 + 0.3275911 * ax);
    const y =
      1 -
      (((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t +
        0.254829592) *
        t) *
        Math.exp(-ax * ax);
    return sign * y;
  }

  function normCdf(x) {
    return 0.5 * (1 + erf(x / Math.SQRT2));
  }

  function zCritical(alpha) {
    if (alpha <= 0.01) return 2.5758293;
    if (alpha >= 0.1) return 1.6448536;
    return 1.95996398;
  }

  function updateAbCalculator() {
    const nA = Math.max(1, Math.round(Number(document.getElementById("ab-nc").value) || 0));
    const cA = Math.min(nA, Math.max(0, Math.round(Number(document.getElementById("ab-cc").value) || 0)));
    const nB = Math.max(1, Math.round(Number(document.getElementById("ab-nv").value) || 0));
    const cB = Math.min(nB, Math.max(0, Math.round(Number(document.getElementById("ab-cv").value) || 0)));
    const alpha = Number(document.getElementById("ab-alpha").value) || 0.05;

    const pA = cA / nA;
    const pB = cB / nB;
    const diff = pB - pA;
    const relLift = pA > 0 ? (diff / pA) * 100 : 0;

    // Two-proportion z-test (pooled SE for p-value, unpooled SE for CI)
    const pPool = (cA + cB) / (nA + nB);
    const sePool = Math.sqrt(Math.max(1e-12, pPool * (1 - pPool) * (1 / nA + 1 / nB)));
    const zStat = diff / sePool;
    const pVal = Math.max(0, Math.min(1, 2 * (1 - normCdf(Math.abs(zStat)))));

    const seUnpooled = Math.sqrt(
      Math.max(1e-12, (pA * (1 - pA)) / nA + (pB * (1 - pB)) / nB)
    );
    const zCrit = zCritical(alpha);
    const ciLo = (diff - zCrit * seUnpooled) * 100;
    const ciHi = (diff + zCrit * seUnpooled) * 100;

    // SRM chi-square test against 50/50 split (df=1 => chi2 = z^2, p = 2*(1-Phi(sqrt(chi2))))
    const totalN = nA + nB;
    const expected = totalN / 2;
    const chi2Srm =
      Math.pow(nA - expected, 2) / expected + Math.pow(nB - expected, 2) / expected;
    const pSrm = Math.max(0, Math.min(1, 2 * (1 - normCdf(Math.sqrt(chi2Srm)))));
    const hasSrm = pSrm < 0.001;

    // Bayesian Beta(c+1, n-c+1) exact moments + normal approximation for P(B > A)
    const a1 = cA + 1;
    const b1 = nA - cA + 1;
    const a2 = cB + 1;
    const b2 = nB - cB + 1;
    const muA = a1 / (a1 + b1);
    const muB = a2 / (a2 + b2);
    const varA = (a1 * b1) / (Math.pow(a1 + b1, 2) * (a1 + b1 + 1));
    const varB = (a2 * b2) / (Math.pow(a2 + b2, 2) * (a2 + b2 + 1));
    const probBgtA = normCdf((muB - muA) / Math.sqrt(varA + varB));

    const liftEl = document.getElementById("ab-kpi-lift");
    liftEl.textContent = `${relLift >= 0 ? "+" : ""}${relLift.toFixed(2)}%`;
    liftEl.className = `metric-val ${relLift >= 0 ? "accent-green" : "accent-rose"}`;
    document.getElementById("ab-kpi-rates").textContent =
      `A: ${(pA * 100).toFixed(2)}% · B: ${(pB * 100).toFixed(2)}% (${diff >= 0 ? "+" : ""}${(diff * 100).toFixed(2)} p.p.)`;

    const sig = pVal < alpha;
    const pEl = document.getElementById("ab-kpi-pval");
    pEl.textContent = pVal < 0.0001 ? "< 0.0001" : pVal.toFixed(4);
    pEl.className = `metric-val ${sig ? "accent-green" : "accent-amber"}`;
    document.getElementById("ab-kpi-z").textContent = `z = ${zStat.toFixed(3)} · α = ${alpha}`;

    document.getElementById("ab-kpi-ci").textContent =
      `[${ciLo >= 0 ? "+" : ""}${ciLo.toFixed(2)}, ${ciHi >= 0 ? "+" : ""}${ciHi.toFixed(2)}] p.p.`;
    document.getElementById("ab-kpi-decision").textContent = hasSrm
      ? "Inválido: corrigir SRM antes de decidir"
      : sig
        ? `Rejeita H₀ (IC ${Math.round((1 - alpha) * 100)}%)`
        : "Não rejeita H₀ (sem evidência suficiente)";

    document.getElementById("ab-kpi-bayes").textContent = `${(probBgtA * 100).toFixed(2)}%`;
    document.getElementById("ab-kpi-srm").textContent =
      `SRM χ² = ${chi2Srm.toFixed(2)} (p = ${pSrm < 0.0001 ? "<0.0001" : pSrm.toFixed(4)})`;

    const srmBanner = document.getElementById("ab-srm-alert");
    const splitA = ((nA / totalN) * 100).toFixed(2);
    const splitB = ((nB / totalN) * 100).toFixed(2);
    if (hasSrm) {
      srmBanner.className = "callout callout-danger";
      srmBanner.innerHTML =
        `<strong>⚠️ ALERTA DE SRM DETECTADO (p = ${pSrm < 0.0001 ? "< 0.0001" : pSrm.toFixed(4)}):</strong> ` +
        `divisão observada ${splitA}% / ${splitB}% desvia significativamente do split 50/50 esperado. ` +
        `Audite randomização, bots ou telemetria antes de interpretar o lift.`;
    } else {
      srmBanner.className = "callout callout-ok";
      srmBanner.innerHTML =
        `<strong>✓ Split 50/50 Saudável (sem SRM):</strong> divisão observada ${splitA}% / ${splitB}% ` +
        `(χ² = ${chi2Srm.toFixed(2)}, p = ${pSrm.toFixed(4)}).`;
    }

    // Plot Normal-approx Beta posteriors
    if (!window.Plotly) return;
    const sdA = Math.sqrt(varA);
    const sdB = Math.sqrt(varB);
    const xMin = Math.max(0, Math.min(muA - 4 * sdA, muB - 4 * sdB));
    const xMax = Math.min(1, Math.max(muA + 4 * sdA, muB + 4 * sdB));
    const steps = 140;
    const xs = [];
    const ysA = [];
    const ysB = [];
    const pdf = (x, mu, sd) =>
      Math.exp(-0.5 * Math.pow((x - mu) / sd, 2)) / (sd * Math.sqrt(2 * Math.PI));

    for (let i = 0; i <= steps; i++) {
      const x = xMin + ((xMax - xMin) * i) / steps;
      xs.push(Number((x * 100).toFixed(4)));
      ysA.push(Number(pdf(x, muA, sdA).toFixed(4)));
      ysB.push(Number(pdf(x, muB, sdB).toFixed(4)));
    }

    const pal = getThemePalette();
    window.Plotly.react(
      "chart-ab-posterior",
      [
        {
          type: "scatter",
          mode: "lines",
          name: `Posterior Controle (${(muA * 100).toFixed(2)}%)`,
          x: xs,
          y: ysA,
          fill: "tozeroy",
          fillcolor: pal.bandFill,
          line: { color: pal.cyan, width: 2.5 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: `Posterior Variante (${(muB * 100).toFixed(2)}%)`,
          x: xs,
          y: ysB,
          fill: "tozeroy",
          fillcolor: "rgba(52, 211, 153, 0.18)",
          line: { color: pal.green, width: 2.5 },
        },
      ],
      baseLayout({
        xaxis: { title: "Taxa de Conversão (%)", gridcolor: pal.grid },
        yaxis: { title: "Densidade Posterior Beta", gridcolor: pal.grid },
        margin: { t: 18, r: 16, b: 60, l: 58 },
      }),
      PLOT_CFG
    );
  }

  function updateCuped() {
    const rho = Number(document.getElementById("ctrl-cuped-rho").value) || 0;
    const varRed = rho * rho;
    const ess = 1 / (1 - varRed);
    const sdFactor = Math.sqrt(1 - varRed);

    document.getElementById("val-cuped-rho").textContent = rho.toFixed(2);
    document.getElementById("cuped-kpi-var").textContent = `${(varRed * 100).toFixed(2)}%`;
    document.getElementById("cuped-kpi-ess").textContent = `${ess.toFixed(2)}×`;
    document.getElementById("cuped-kpi-save").textContent = `${(varRed * 100).toFixed(1)}%`;
    document.getElementById("cuped-kpi-sd").textContent = `${sdFactor.toFixed(3)}×`;
  }

  function renderAbBenchmarks() {
    if (!state.data || !window.Plotly) return;
    const ab = state.data.ab_testing;
    const pal = getThemePalette();

    const vals = [
      ab.aa_type1.type1_error * 100,
      ab.peeking.naive_type1 * 100,
      ab.peeking.obf_type1 * 100,
    ];

    window.Plotly.react(
      "chart-ab-peeking",
      [
        {
          type: "bar",
          x: ["A/A Single Look", "Peeking Ingênuo (K=5)", "O'Brien-Fleming (K=5)"],
          y: vals,
          marker: { color: [pal.cyan, pal.rose, pal.green] },
          text: vals.map((v) => `${v.toFixed(3)}%`),
          textposition: "outside",
        },
        {
          type: "scatter",
          mode: "lines",
          name: "Alvo Nominal α = 5%",
          x: ["A/A Single Look", "Peeking Ingênuo (K=5)", "O'Brien-Fleming (K=5)"],
          y: [5, 5, 5],
          line: { color: pal.amber, dash: "dash", width: 2 },
        },
      ],
      baseLayout({
        yaxis: { title: "Taxa Empírica de Erro Tipo I (%)", range: [0, 16.5], gridcolor: pal.grid },
        margin: { t: 24, r: 16, b: 64, l: 58 },
      }),
      PLOT_CFG
    );

    const looks = ab.peeking.obf_boundaries.map((_, i) => `Look ${i + 1}`);
    window.Plotly.react(
      "chart-ab-obf",
      [
        {
          type: "scatter",
          mode: "lines+markers+text",
          name: "Fronteira O'Brien-Fleming",
          x: looks,
          y: ab.peeking.obf_boundaries,
          text: ab.peeking.obf_boundaries.map((z) => z.toFixed(2)),
          textposition: "top center",
          line: { color: pal.green, width: 2.8 },
          marker: { size: 8 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "Corte Ingênuo (z = 1.96)",
          x: looks,
          y: looks.map(() => 1.96),
          line: { color: pal.rose, dash: "dash", width: 2 },
        },
      ],
      baseLayout({
        yaxis: { title: "Valor Crítico |z|", range: [1.5, 5.2], gridcolor: pal.grid },
        margin: { t: 24, r: 16, b: 64, l: 56 },
      }),
      PLOT_CFG
    );
  }

  /* ==========================================================================
     TAB 4: HYBRID RAG & EVAL ENGINE
     ========================================================================== */
  function renderRag() {
    if (!state.data) return;
    const rag = state.data.rag;
    const pal = getThemePalette();

    document.getElementById("rag-kpi-corpus").textContent =
      `${rag.corpus.n_documents} papers · ${rag.corpus.n_chunks} chunks`;
    document.getElementById("rag-kpi-backend").textContent =
      `${rag.embedder_backend} · ${rag.golden.n_queries} queries golden`;

    const hrr = rag.metrics.hybrid_rrf_rerank;
    document.getElementById("rag-kpi-r1").textContent = `R@1 ${(hrr.recall_at_1 * 100).toFixed(2)}%`;
    document.getElementById("rag-kpi-r5").textContent =
      `R@5 ${(hrr.recall_at_5 * 100).toFixed(1)}% · MRR@10 ${hrr.mrr_at_10.toFixed(4)} · NDCG@5 ${hrr.ndcg_at_5.toFixed(4)}`;

    document.getElementById("rag-kpi-abstain").textContent = `${(hrr.abstention_accuracy * 100).toFixed(1)}%`;
    document.getElementById("rag-kpi-faith").textContent = `${(hrr.faithfulness * 100).toFixed(1)}%`;

    document.getElementById("rag-honest-note").innerHTML =
      `<strong>Nota de Honestidade Empírica:</strong> ${escapeHtml(rag.honest_note)}`;

    const stratKeys = ["bm25_only", "dense_only", "hybrid_rrf", "hybrid_rrf_rerank"];
    const stratLabels = {
      bm25_only: "BM25 Only",
      dense_only: "Dense (LSA 128d)",
      hybrid_rrf: "Hybrid RRF",
      hybrid_rrf_rerank: "Hybrid RRF + Rerank",
    };
    const metricKeys = [
      { key: "recall_at_1", label: "Recall@1" },
      { key: "recall_at_5", label: "Recall@5" },
      { key: "mrr_at_10", label: "MRR@10" },
      { key: "ndcg_at_5", label: "NDCG@5" },
      { key: "abstention_accuracy", label: "Abstention Acc." },
    ];
    const stratColors = [pal.slate, pal.amber, pal.cyan, pal.green];

    const metricTraces = stratKeys.map((sk, idx) => ({
      type: "bar",
      name: stratLabels[sk],
      x: metricKeys.map((m) => m.label),
      y: metricKeys.map((m) => rag.metrics[sk][m.key]),
      marker: { color: stratColors[idx] },
    }));

    if (window.Plotly) {
      window.Plotly.react(
        "chart-rag-metrics",
        metricTraces,
        baseLayout({
          barmode: "group",
          yaxis: { title: "Score (0–1)", range: [0, 1.08], gridcolor: pal.grid },
          margin: { t: 18, r: 16, b: 68, l: 52 },
        }),
        PLOT_CFG
      );

      window.Plotly.react(
        "chart-rag-latency",
        [
          {
            type: "bar",
            name: "Retrieval (ms)",
            x: stratKeys.map((k) => stratLabels[k]),
            y: stratKeys.map((k) => rag.metrics[k].avg_latency_ms),
            marker: { color: pal.indigo },
          },
          {
            type: "bar",
            name: "End-to-End (ms)",
            x: stratKeys.map((k) => stratLabels[k]),
            y: stratKeys.map((k) => rag.metrics[k].avg_e2e_latency_ms),
            marker: { color: pal.violet, opacity: 0.72 },
          },
        ],
        baseLayout({
          barmode: "group",
          yaxis: { title: "Latência Média (ms)", gridcolor: pal.grid },
          margin: { t: 18, r: 16, b: 68, l: 56 },
        }),
        PLOT_CFG
      );
    }

    // Populate category dropdown once
    const catSelect = document.getElementById("rag-cat-filter");
    if (catSelect && catSelect.options.length <= 1) {
      const cats = [...new Set(rag.sample_papers.map((p) => p.primary_category))].sort();
      cats.forEach((cat) => {
        const opt = document.createElement("option");
        opt.value = cat;
        opt.textContent = cat;
        catSelect.appendChild(opt);
      });
    }

    renderRagPapersTable();
  }

  function renderRagPapersTable() {
    if (!state.data) return;
    const query = (document.getElementById("rag-search").value || "").trim().toLowerCase();
    const cat = document.getElementById("rag-cat-filter").value || "ALL";
    const papers = state.data.rag.sample_papers.filter((p) => {
      if (cat !== "ALL" && p.primary_category !== cat) return false;
      if (!query) return true;
      return (
        p.title.toLowerCase().includes(query) ||
        p.arxiv_id.toLowerCase().includes(query) ||
        p.primary_category.toLowerCase().includes(query) ||
        p.authors.toLowerCase().includes(query) ||
        p.summary_excerpt.toLowerCase().includes(query)
      );
    });

    const tbody = document.getElementById("rag-papers-body");
    if (papers.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5">Nenhum paper corresponde ao filtro atual.</td></tr>`;
    } else {
      tbody.innerHTML = papers
        .map(
          (p) => `
          <tr>
            <td class="mono">
              <a href="https://arxiv.org/abs/${encodeURIComponent(p.arxiv_id)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(p.arxiv_id)} ↗
              </a>
            </td>
            <td><span class="badge-inline badge-cat">${escapeHtml(p.primary_category)}</span></td>
            <td>
              <div class="paper-title">${escapeHtml(p.title)}</div>
              <div class="paper-summary">${escapeHtml(p.summary_excerpt)}</div>
              <div class="paper-authors">${escapeHtml(p.authors)}</div>
            </td>
            <td class="mono">${p.n_chunks}</td>
            <td class="mono">${escapeHtml(p.published)}</td>
          </tr>
        `
        )
        .join("");
    }
    document.getElementById("rag-papers-count").textContent =
      `Exibindo ${papers.length} de ${state.data.rag.sample_papers.length} papers da amostra (corpus total: ${state.data.rag.corpus.n_documents} papers / ${state.data.rag.corpus.n_chunks} chunks).`;
  }

  /* ==========================================================================
     TAB 5: LOCAL MEDALLION LAKEHOUSE (2.96M ROWS)
     ========================================================================== */
  function renderLakehouse() {
    if (!state.data) return;
    const lh = state.data.lakehouse;
    const ds = lh.dataset;
    const q = lh.quality_summary;
    const b = lh.benchmark;
    const pal = getThemePalette();

    document.getElementById("lh-kpi-bronze").textContent = `${fmtInt(ds.bronze_rows)} linhas`;
    document.getElementById("lh-kpi-split").textContent =
      `${fmtInt(ds.silver_valid_rows)} Silver (${(q.row_conservation.valid_rate * 100).toFixed(2)}%) + ${fmtInt(ds.silver_quarantine_rows)} Quarentena (${(ds.quarantine_rate * 100).toFixed(2)}%)`;

    document.getElementById("lh-kpi-quality").textContent =
      `${q.passed_checks}/${q.total_checks} ${q.status}`;

    document.getElementById("lh-kpi-revenue").textContent = fmtUSD(ds.total_revenue_usd);
    document.getElementById("lh-kpi-corridors").textContent =
      `${ds.gold_daily_kpis_rows} dias · ${fmtInt(ds.gold_zone_corridors_rows)} corredores · ${ds.daily_revenue_anomalies} anomalias`;

    document.getElementById("lh-kpi-speedup").textContent = `${b.speedup_ratio.toFixed(2)}× mais rápido`;
    document.getElementById("lh-kpi-times").textContent =
      `Polars ${b.engines.polars.avg_ms.toFixed(2)} ms vs. DuckDB ${b.engines.duckdb.avg_ms.toFixed(2)} ms`;

    // Daily Revenue + 7d Rolling Avg + Anomalies
    if (window.Plotly) {
      const daily = lh.daily_kpis;
      const anomalies = daily.filter((d) => d.is_anomaly);
      window.Plotly.react(
        "chart-lh-daily",
        [
          {
            type: "scatter",
            mode: "lines+markers",
            name: "Receita Diária ($)",
            x: daily.map((d) => d.pickup_date),
            y: daily.map((d) => d.total_revenue),
            line: { color: pal.cyan, width: 2.6 },
            marker: { size: 5 },
            hovertemplate: "%{x}<br>Receita: $%{y:,.2f}<extra></extra>",
          },
          {
            type: "scatter",
            mode: "lines",
            name: "Média Móvel 7d Retroativa",
            x: daily.map((d) => d.pickup_date),
            y: daily.map((d) => d.rolling_7d_revenue_avg),
            line: { color: pal.amber, width: 2, dash: "dot" },
            hovertemplate: "%{x}<br>MM 7d: $%{y:,.2f}<extra></extra>",
          },
          {
            type: "scatter",
            mode: "markers+text",
            name: "Anomalia (|z| > 2.5)",
            x: anomalies.map((d) => d.pickup_date),
            y: anomalies.map((d) => d.total_revenue),
            text: anomalies.map(
              (d) => `z=${d.revenue_zscore > 0 ? "+" : ""}${d.revenue_zscore.toFixed(2)}`
            ),
            textposition: anomalies.map((d) =>
              d.revenue_zscore > 0 ? "top center" : "bottom center"
            ),
            marker: { color: pal.rose, size: 12, symbol: "diamond" },
          },
        ],
        baseLayout({
          xaxis: { title: "Data (Jan/2024)", gridcolor: pal.grid },
          yaxis: { title: "Receita Total (USD)", gridcolor: pal.grid },
          margin: { t: 22, r: 20, b: 68, l: 74 },
        }),
        PLOT_CFG
      );

      // Quarantine Rejection Reasons
      const reasonLabels = {
        non_positive_distance: "Distância ≤ 0",
        non_positive_fare: "Tarifa ≤ 0",
        invalid_trip_duration: "Duração Inválida",
        unknown_or_null_zone: "Zona Desconhecida/Nula",
        out_of_month_pickup: "Fora do Mês Jan/24",
      };
      const reasons = [...ds.top_rejection_reasons].reverse();
      window.Plotly.react(
        "chart-lh-quarantine",
        [
          {
            type: "bar",
            orientation: "h",
            x: reasons.map((r) => r.row_count),
            y: reasons.map((r) => reasonLabels[r.rejection_reason] || r.rejection_reason),
            marker: { color: pal.rose },
            text: reasons.map(
              (r) => `${fmtInt(r.row_count)} (${(r.share_of_quarantine * 100).toFixed(1)}%)`
            ),
            textposition: "outside",
          },
        ],
        baseLayout({
          xaxis: { title: "Linhas em Quarentena", gridcolor: pal.grid, range: [0, 48000] },
          yaxis: { automargin: true, gridcolor: "transparent" },
          margin: { t: 16, r: 44, b: 48, l: 165 },
          showlegend: false,
        }),
        PLOT_CFG
      );

      // Benchmark Polars vs DuckDB Throughput
      const polarsM = b.engines.polars.throughput_rows_per_sec / 1e6;
      const duckM = b.engines.duckdb.throughput_rows_per_sec / 1e6;
      window.Plotly.react(
        "chart-lh-bench",
        [
          {
            type: "bar",
            x: ["Polars LazyFrame", "DuckDB SQL"],
            y: [Number(polarsM.toFixed(2)), Number(duckM.toFixed(2))],
            marker: { color: [pal.green, pal.amber] },
            text: [
              `${polarsM.toFixed(2)}M rows/s (${b.engines.polars.avg_ms.toFixed(1)} ms)`,
              `${duckM.toFixed(2)}M rows/s (${b.engines.duckdb.avg_ms.toFixed(1)} ms)`,
            ],
            textposition: "outside",
          },
        ],
        baseLayout({
          yaxis: { title: "Throughput (Milhões de linhas/s)", range: [0, 8.6], gridcolor: pal.grid },
          margin: { t: 26, r: 16, b: 50, l: 60 },
          showlegend: false,
        }),
        PLOT_CFG
      );
    }

    // Lineage Columns (Bronze / Silver / Gold)
    const layers = ["bronze", "silver", "gold"];
    const layerTitle = {
      bronze: "🥉 Bronze (Staging)",
      silver: "🥈 Silver (Valid + Quarantine)",
      gold: "🥇 Gold (Data Marts)",
    };
    const grid = document.getElementById("lh-lineage-grid");
    grid.innerHTML = layers
      .map((layer) => {
        const nodes = lh.lineage.nodes.filter((n) => n.layer === layer);
        const nodesHtml = nodes
          .map(
            (n) => `
            <div class="lineage-node">
              <div class="lineage-node-name">${escapeHtml(n.name)}</div>
              <div class="lineage-node-meta">
                ${fmtInt(n.row_count)} linhas · ${(n.duration_ms / 1000).toFixed(2)}s · <code>${escapeHtml(n.sql_path)}</code>
              </div>
            </div>
          `
          )
          .join("");
        return `<div class="lineage-col"><h4>${layerTitle[layer]}</h4>${nodesHtml}</div>`;
      })
      .join("");
  }

  /* -------------------- Wire Event Listeners -------------------- */
  function wireEvents() {
    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => activateTab(btn.dataset.tab));
    });

    // Churn model toggle
    document.querySelectorAll("[data-churn-model]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.churnModel = btn.dataset.churnModel;
        document.querySelectorAll("[data-churn-model]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        updateChurnSimulation();
      });
    });

    // Churn sliders
    [
      "ctrl-margin",
      "ctrl-save",
      "ctrl-loyal",
      "ctrl-discount",
      "ctrl-months",
      "ctrl-contact",
      "ctrl-cap",
    ].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("input", updateChurnSimulation);
    });

    // Churn reset button
    const resetBtn = document.getElementById("churn-reset-btn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        if (!state.data) return;
        const d = state.data.churn.economics_defaults;
        document.getElementById("ctrl-margin").value = Math.round(d.gross_margin * 100);
        document.getElementById("ctrl-save").value = Math.round(d.save_rate * 100);
        document.getElementById("ctrl-loyal").value = Math.round(d.loyal_take_rate * 100);
        document.getElementById("ctrl-discount").value = Math.round(d.offer_discount_pct * 100);
        document.getElementById("ctrl-months").value = d.offer_months;
        document.getElementById("ctrl-contact").value = d.contact_cost;
        document.getElementById("ctrl-cap").value = 100;
        updateChurnSimulation();
      });
    }

    // Macro band toggle
    document.querySelectorAll("[data-macro-band]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.macroBand = btn.dataset.macroBand;
        document.querySelectorAll("[data-macro-band]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        renderMacro();
      });
    });

    // A/B inputs
    ["ab-nc", "ab-cc", "ab-nv", "ab-cv", "ab-alpha"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("input", updateAbCalculator);
    });

    // A/B presets
    const presets = {
      win: { nc: 15000, cc: 1500, nv: 15000, cv: 1655, alpha: "0.05" },
      aa: { nc: 10000, cc: 1000, nv: 10000, cv: 1012, alpha: "0.05" },
      srm: { nc: 10600, cc: 1060, nv: 9400, cv: 1025, alpha: "0.05" },
      underpowered: { nc: 800, cc: 80, nv: 800, cv: 92, alpha: "0.05" },
    };
    document.querySelectorAll("[data-ab-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = presets[btn.dataset.abPreset];
        if (!p) return;
        document.getElementById("ab-nc").value = p.nc;
        document.getElementById("ab-cc").value = p.cc;
        document.getElementById("ab-nv").value = p.nv;
        document.getElementById("ab-cv").value = p.cv;
        document.getElementById("ab-alpha").value = p.alpha;
        updateAbCalculator();
      });
    });

    // CUPED slider
    const cupedSlider = document.getElementById("ctrl-cuped-rho");
    if (cupedSlider) cupedSlider.addEventListener("input", updateCuped);

    // RAG paper search & category filter
    const ragSearch = document.getElementById("rag-search");
    const ragCat = document.getElementById("rag-cat-filter");
    if (ragSearch) ragSearch.addEventListener("input", renderRagPapersTable);
    if (ragCat) ragCat.addEventListener("change", renderRagPapersTable);

    // Resize Plotly cleanly on viewport changes
    window.addEventListener("resize", () => {
      if (!window.Plotly) return;
      document.querySelectorAll(`#panel-${state.activeTab} .js-plotly-plot`).forEach((el) => {
        window.Plotly.Plots.resize(el);
      });
    });
  }

  /* -------------------- Bootstrap -------------------- */
  async function boot() {
    initTheme();
    wireEvents();

    const loading = document.getElementById("loading-banner");
    const errorBox = document.getElementById("error-banner");

    try {
      const resp = await fetch(DATA_URL, { cache: "no-store" });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} ao carregar ${DATA_URL}`);
      }
      state.data = await resp.json();

      if (loading) loading.classList.add("hidden");
      const footerStamp = document.getElementById("footer-exported-at");
      if (footerStamp && state.data.meta && state.data.meta.exported_at_utc) {
        footerStamp.textContent = `Artefatos exportados em ${state.data.meta.exported_at_utc.slice(0, 10)}`;
      }

      const hashTab = window.location.hash.replace("#", "").trim();
      const initialTab = ["churn", "macro", "ab", "rag", "lakehouse"].includes(hashTab)
        ? hashTab
        : "churn";
      activateTab(initialTab, false);
    } catch (err) {
      if (loading) loading.classList.add("hidden");
      if (errorBox) {
        errorBox.classList.remove("hidden");
        errorBox.textContent =
          `Erro ao carregar os dados do portfólio (${err.message}). ` +
          `Se estiver abrindo localmente via file://, sirva a pasta docs/ com um servidor HTTP local (ex.: python -m http.server --directory docs).`;
      }
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
