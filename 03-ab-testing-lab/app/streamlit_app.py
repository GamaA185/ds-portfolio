"""Laboratório interativo de A/B Testing (Streamlit)."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from ab_testing_lab.bayesian import (
    beta_binomial_analysis,
    normal_bayes_continuous,
    posterior_density,
)
from ab_testing_lab.cuped import cuped_analysis
from ab_testing_lab.diagnostics import obrien_fleming_boundaries, srm_check
from ab_testing_lab.frequentist import (
    mde_proportions,
    power_proportions,
    sample_size_continuous,
    sample_size_proportions,
    two_proportion_ztest,
)
from ab_testing_lab.simulation import simulate_peeking

st.set_page_config(page_title="A/B Testing Lab", page_icon="🧪", layout="wide")
st.title("🧪 A/B Testing Lab")
st.caption(
    "Calculadora e simulador profissional: frequentista, bayesiano, CUPED, SRM e sequencial."
)

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "Analisador A/B",
        "Planejador de Amostra & Poder",
        "Laboratório CUPED",
        "Peeking vs. Teste Sequencial",
    ]
)

# ---------------------------------------------------------------- Tab 1
with tab1:
    st.subheader("Analisador A/B (Frequentista + Bayesiano)")
    c1, c2, c3 = st.columns(3)
    n_a = c1.number_input("Usuários A (controle)", 100, 10_000_000, 10_000, step=100)
    x_a = c1.number_input("Conversões A", 0, 10_000_000, 1_000, step=10)
    n_b = c2.number_input("Usuários B (variante)", 100, 10_000_000, 10_000, step=100)
    x_b = c2.number_input("Conversões B", 0, 10_000_000, 1_100, step=10)
    alpha = c3.select_slider("Nível de significância (α)", [0.01, 0.05, 0.10], value=0.05)
    split = c3.slider("Proporção esperada em A", 0.1, 0.9, 0.5, 0.05)

    if x_a > n_a or x_b > n_b:
        st.error("Conversões não podem exceder o número de usuários.")
    else:
        srm = srm_check([n_a, n_b], [split, 1 - split])
        if srm.severity == "critical":
            st.error(f"🚨 SRM CRÍTICO (p={srm.p_value:.2e}). Resultados não são confiáveis.")
        elif srm.severity == "warning":
            st.warning(f"⚠️ Possível SRM (p={srm.p_value:.4f}). Investigue a randomização.")
        else:
            st.success(f"✅ Sem SRM detectado (p={srm.p_value:.3f}).")

        res = two_proportion_ztest(x_a, n_a, x_b, n_b, alpha)
        bay = beta_binomial_analysis(x_a, n_a, x_b, n_b)
        f_col, b_col = st.columns(2)
        with f_col:
            st.markdown("#### Frequentista")
            m1, m2, m3 = st.columns(3)
            m1.metric("Lift absoluto", f"{res.abs_lift:+.2%}")
            m2.metric("Lift relativo", f"{res.rel_lift:+.2%}")
            m3.metric("p-valor", f"{res.p_value:.4f}")
            st.write(
                f"z = {res.z_stat:.3f} · IC {1 - alpha:.0%} (abs): "
                f"[{res.ci_low:+.3%}, {res.ci_high:+.3%}] · "
                + ("**significativo**" if res.significant else "não significativo")
            )
        with b_col:
            st.markdown("#### Bayesiano (Beta-Binomial)")
            m1, m2, m3 = st.columns(3)
            m1.metric("P(B > A)", f"{bay.prob_b_beats_a:.1%}")
            m2.metric("Perda esperada (B)", f"{bay.expected_loss_b:.4%}")
            m3.metric("Lift rel. médio", f"{bay.rel_lift_mean:+.2%}")
            st.write(
                f"IC crível 95% do lift relativo: "
                f"[{bay.rel_lift_ci_low:+.2%}, {bay.rel_lift_ci_high:+.2%}]"
            )

        xa, ya = posterior_density(x_a, n_a)
        xb, yb = posterior_density(x_b, n_b)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xa, y=ya, name="A", fill="tozeroy", opacity=0.6))
        fig.add_trace(go.Scatter(x=xb, y=yb, name="B", fill="tozeroy", opacity=0.6))
        fig.update_layout(
            title="Distribuições posteriores da taxa de conversão",
            xaxis_title="Taxa de conversão",
            yaxis_title="Densidade",
            xaxis_tickformat=".1%",
        )
        st.plotly_chart(fig, use_container_width=True)

        with st.expander("Métrica contínua (exemplo bayesiano normal)"):
            rng = np.random.default_rng(0)
            demo = normal_bayes_continuous(rng.normal(10, 3, 500), rng.normal(10.3, 3, 500))
            st.write(f"Demonstração com dados sintéticos: P(B > A) = {demo.prob_b_beats_a:.1%}")

# ---------------------------------------------------------------- Tab 2
with tab2:
    st.subheader("Planejador de Amostra & Curva de Poder")
    c1, c2, c3, c4 = st.columns(4)
    base = c1.slider("Taxa base", 0.01, 0.60, 0.10, 0.01)
    mde_rel = c2.slider("MDE relativo", 0.01, 0.50, 0.10, 0.01)
    alpha2 = c3.select_slider("α", [0.01, 0.05, 0.10], value=0.05, key="a2")
    pw = c4.select_slider("Poder", [0.7, 0.8, 0.9, 0.95], value=0.8)
    mde_abs = base * mde_rel
    if base + mde_abs >= 1:
        st.error("Taxa base + MDE deve ser menor que 100%.")
    else:
        n_req = sample_size_proportions(base, mde_abs, alpha2, pw)
        st.metric("Amostra necessária por grupo", f"{n_req:,}")
        st.caption(f"Total: {2 * n_req:,} usuários. MDE absoluto: {mde_abs:.2%}.")
        n_grid = np.unique(np.geomspace(max(100, n_req // 10), n_req * 4, 60).astype(int))
        mdes = [mde_proportions(base, n, alpha2, pw) for n in n_grid]
        pows = [power_proportions(base, mde_abs, n, alpha2) for n in n_grid]
        g1, g2 = st.columns(2)
        f1 = go.Figure(go.Scatter(x=n_grid, y=np.array(mdes) / base, mode="lines"))
        f1.update_layout(
            title="MDE relativo vs N por grupo",
            xaxis_title="N por grupo",
            yaxis_title="MDE relativo",
            yaxis_tickformat=".0%",
        )
        g1.plotly_chart(f1, use_container_width=True)
        f2 = go.Figure(go.Scatter(x=n_grid, y=pows, mode="lines"))
        f2.add_hline(y=pw, line_dash="dash")
        f2.add_vline(x=n_req, line_dash="dot")
        f2.update_layout(
            title="Curva de poder vs N por grupo",
            xaxis_title="N por grupo",
            yaxis_title="Poder",
            yaxis_tickformat=".0%",
        )
        g2.plotly_chart(f2, use_container_width=True)
        sigma = st.number_input("Métrica contínua: desvio padrão σ", 0.1, 1000.0, 10.0)
        st.write(
            f"Para detectar diferença de 1.0 com σ={sigma:g}: "
            f"**{sample_size_continuous(sigma, 1.0, alpha2, pw):,}** por grupo."
        )

# ---------------------------------------------------------------- Tab 3
with tab3:
    st.subheader("Laboratório CUPED")
    c1, c2, c3 = st.columns(3)
    rho = c1.slider("Correlação ρ (pré vs. pós)", 0.0, 0.95, 0.70, 0.05)
    n_c = c2.slider("Amostra por grupo", 200, 20_000, 2_000, 200)
    eff = c3.slider("Efeito verdadeiro (em desvios padrão)", 0.0, 0.3, 0.05, 0.01)
    rng = np.random.default_rng(123)
    x = rng.standard_normal(2 * n_c)
    y = rho * x + np.sqrt(1 - rho**2) * rng.standard_normal(2 * n_c)
    y[n_c:] += eff
    cr = cuped_analysis(y[:n_c], x[:n_c], y[n_c:], x[n_c:])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Redução de variância", f"{cr.variance_reduction:.1%}")
    m2.metric("Multiplicador de amostra efetiva", f"{cr.ess_multiplier:.2f}×")
    m3.metric("p-valor antes", f"{cr.before.p_value:.4f}")
    m4.metric("p-valor depois", f"{cr.after.p_value:.4f}")
    fig = go.Figure()
    for name, r in (("Sem CUPED", cr.before), ("Com CUPED", cr.after)):
        fig.add_trace(
            go.Scatter(
                x=[r.mean_diff],
                y=[name],
                mode="markers",
                error_x={
                    "type": "data",
                    "symmetric": False,
                    "array": [r.ci_high - r.mean_diff],
                    "arrayminus": [r.mean_diff - r.ci_low],
                },
                name=name,
            )
        )
    fig.add_vline(x=0, line_dash="dash")
    fig.update_layout(title="Efeito estimado e IC 95%", xaxis_title="Diferença de médias")
    st.plotly_chart(fig, use_container_width=True)
    w_b = cr.before.ci_high - cr.before.ci_low
    w_a = cr.after.ci_high - cr.after.ci_low
    st.write(f"Largura do IC: {w_b:.4f} → {w_a:.4f} ({1 - w_a / w_b:.1%} mais estreito).")

# ---------------------------------------------------------------- Tab 4
with tab4:
    st.subheader("Peeking vs. Teste Sequencial (O'Brien-Fleming)")
    c1, c2 = st.columns(2)
    k = c1.slider("Número de looks (K)", 2, 10, 5)
    sims = c2.select_slider("Simulações", [1_000, 2_000, 5_000, 10_000], value=2_000)

    @st.cache_data(show_spinner=False)
    def _peek(k: int, sims: int):
        return simulate_peeking(n_looks=k, n_sims=sims, return_paths=30)

    @st.cache_data(show_spinner=False)
    def _obf(k: int):
        return obrien_fleming_boundaries(k)

    out = _peek(k, sims)
    bounds = _obf(k)
    m1, m2 = st.columns(2)
    m1.metric("Falso positivo: peeking ingênuo", f"{out['naive_type1']:.1%}")
    m2.metric("Falso positivo: O'Brien-Fleming", f"{out['obf_type1']:.1%}")
    looks = np.arange(1, k + 1)
    fig = go.Figure()
    for path in out["paths"]:
        fig.add_trace(
            go.Scatter(
                x=looks, y=path, mode="lines", line={"width": 1}, opacity=0.25, showlegend=False
            )
        )
    fig.add_trace(go.Scatter(x=looks, y=bounds, name="O'Brien-Fleming", line={"color": "red"}))
    fig.add_trace(go.Scatter(x=looks, y=-bounds, showlegend=False, line={"color": "red"}))
    fig.add_hline(y=1.96, line_dash="dash", annotation_text="z=1.96 (ingênuo)")
    fig.add_hline(y=-1.96, line_dash="dash")
    fig.update_layout(
        title="Trajetórias z sob A/A e fronteiras", xaxis_title="Look", yaxis_title="z"
    )
    st.plotly_chart(fig, use_container_width=True)
