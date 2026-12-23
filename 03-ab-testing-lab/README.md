# 🧪 A/B Testing Lab — Calculadora & Simulador Profissional

Motor estatístico completo para experimentação online, com **análise frequentista e bayesiana, planejamento de amostra/poder, CUPED, diagnóstico de SRM e teste sequencial (O'Brien-Fleming)**, validado por simulações Monte Carlo determinísticas e exposto em um laboratório interativo Streamlit.

> **Destaque:** cada afirmação estatística do projeto é verificada empiricamente — erro tipo I ≈ 5%, poder ≈ 80%, inflação de falsos positivos por *peeking* e redução de variância do CUPED ≈ ρ².

## Arquitetura

```mermaid
flowchart LR
    subgraph Engine["src/ab_testing_lab"]
        F["frequentist.py: z-test, Welch, poder, MDE, Bonferroni/BH"]
        B["bayesian.py: Beta-Binomial, Normal MC"]
        C["cuped.py: theta = Cov/Var"]
        D["diagnostics.py: SRM, fronteiras OBF"]
        S["simulation.py: Monte Carlo vetorizado"]
    end
    S --> F
    S --> D
    C --> F
    S --> CLI["cli.py: ab-sim"]
    CLI --> J[("artifacts/simulation_benchmarks.json")]
    F --> APP["app/streamlit_app.py"]
    B --> APP
    C --> APP
    D --> APP
    S --> APP
    T["tests: pytest + AppTest"] -.valida.-> Engine
    T -.valida.-> APP
```

## Resumo matemático

- **Teste z de duas proporções:** $z = \dfrac{\hat p_B - \hat p_A}{\sqrt{\hat p(1-\hat p)(1/n_A + 1/n_B)}}$, com $\hat p$ agrupado; IC do lift absoluto com variância não agrupada; IC do lift relativo pelo método delta em $\log(\hat p_B/\hat p_A)$.
- **Welch:** $t = \dfrac{\bar y_B - \bar y_A}{\sqrt{s_A^2/n_A + s_B^2/n_B}}$, graus de liberdade de Welch–Satterthwaite, d de Cohen com desvio padrão combinado.
- **Tamanho de amostra (proporções):** $n = \dfrac{\left(z_{1-\alpha/2}\sqrt{2\bar p\bar q} + z_{1-\beta}\sqrt{p_1q_1 + p_2q_2}\right)^2}{\Delta^2}$; contínuo: $n = 2\left(\sigma (z_{1-\alpha/2}+z_{1-\beta})/\Delta\right)^2$. O **MDE** é obtido invertendo a função de poder (`brentq`).
- **Múltiplos testes:** Bonferroni ($p\cdot m$) e Benjamini–Hochberg (q-values com monotonicidade, controle de FDR).
- **Bayesiano:** posteriors $\text{Beta}(1+x,\,1+n-x)$; $P(B>A)$, perda esperada $\mathbb{E}[\max(p_A-p_B,0)]$ e IC crível 95% do lift relativo por Monte Carlo; métricas contínuas via aproximação normal (forma fechada para $P$ e perda).
- **CUPED:** $\theta = \mathrm{Cov}(Y,X)/\mathrm{Var}(X)$, $Y_{cuped} = Y - \theta (X - \bar X)$. Redução de variância $= \rho^2$; multiplicador de amostra efetiva $= 1/(1-\rho^2)$.
- **SRM:** qui-quadrado de aderência; $p<0{,}001$ crítico, $p<0{,}01$ alerta.
- **Teste sequencial O'Brien-Fleming:** fronteiras $z_k = c\sqrt{K/k}$; a constante $c$ é calibrada numericamente (integração recursiva de Armitage–McPherson–Rowe) para que o erro tipo I global seja exatamente $\alpha$. Para $K=5$: `4.560, 3.224, 2.633, 2.280, 2.039` (coincide com a literatura).

## Benchmarks Monte Carlo (`artifacts/simulation_benchmarks.json`)

Seeds fixas → resultados 100% reprodutíveis.

| Benchmark | Configuração | Empírico | Esperado |
|---|---|---:|---|
| Erro tipo I A/A | p=10%, 5.000/braço, 20.000 sims, α=5% | **4,775%** | ≈ 5% |
| Poder empírico | 10% → 11% (+10% rel.), N=14.751/braço, 20.000 sims | **80,345%** | ≈ 80% |
| Peeking ingênuo | K=5 looks, 1.000/look, 20.000 sims | **13,745%** | > 12% (inflação ~2,7×) |
| O'Brien-Fleming | K=5 looks, mesmas simulações | **4,900%** | ≤ 5% |
| CUPED | ρ=0,70, 2.000/braço, 2.000 sims | **48,976%** de redução | ρ² = 49% |

Multiplicador de amostra efetiva do CUPED (ρ=0,70): **1,96×**; desvio padrão do estimador do efeito cai de 0,03156 para 0,02240.

## Laboratório Streamlit

1. **Analisador A/B** — z-test + Beta-Binomial, alerta automático de SRM, curvas posteriores Plotly.
2. **Planejador de Amostra & Poder** — N necessário, curva MDE vs. N e curva de poder.
3. **Laboratório CUPED** — sliders de ρ e N; redução de variância e estreitamento do IC ao vivo.
4. **Peeking vs. Sequencial** — trajetórias z simuladas sob A/A contra as fronteiras O'Brien-Fleming.

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/) e Python 3.11.

**Windows (PowerShell)**

```powershell
uv sync --python 3.11
uv run ab-sim                       # benchmarks + artifacts/simulation_benchmarks.json
uv run pytest -v
uv run streamlit run app/streamlit_app.py
# atalhos: .\tasks.ps1 setup | sim | test | lint | format | app | all
```

**Linux / macOS**

```bash
make setup && make sim && make test && make app
```

**Docker**

```bash
docker build -t ab-testing-lab . && docker run -p 8501:8501 ab-testing-lab
```

## Qualidade

`ruff check`, `ruff format --check` e `pytest` (28 testes, incluindo verificações Monte Carlo e o teste headless do app com `streamlit.testing.v1.AppTest`) rodam no CI (`.github/workflows/ci.yml`).

## Estrutura

```text
src/ab_testing_lab/  frequentist.py · bayesian.py · cuped.py · diagnostics.py · simulation.py · cli.py
app/streamlit_app.py
tests/               test_frequentist · test_bayesian · test_cuped · test_diagnostics · test_app
artifacts/           simulation_benchmarks.json
```
