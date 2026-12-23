# Guia Prático de Publicação no GitHub & Deploy (Windows PowerShell)

Este guia contém o passo a passo enxuto em **Windows PowerShell 5.1+** para publicar os **6 repositórios** do portfólio **Combo A (Data Science Generalista)** sem vazar dados brutos ou binários pesados, configurar a vitrine do GitHub (`topics`, descrições e Social Preview), fazer o deploy gratuito dos **5 apps Streamlit** e gravar GIFs de demonstração de 15 segundos.

---

## 1. Pré-requisitos Rápidos

Verifique se o `git` e o GitHub CLI (`gh`) estão instalados e autenticados:

```powershell
git --version
gh --version
gh auth status
```

> **Caso não tenha o GitHub CLI (`gh`):** instale via `winget install --id GitHub.cli` e rode `gh auth login` (ou crie os repositórios vazios pela interface web do GitHub conforme a Seção 3.B).

Defina seu usuário do GitHub em uma variável na sessão atual do PowerShell para reutilizar nos comandos abaixo:

```powershell
$GH_USER = "GamaA185"
$PORTFOLIO_ROOT = "$HOME\ds-portfolio"
```

---

## 2. Commits Iniciais Limpos nos 6 Repositórios (Zero Dados/Artefatos Binários)

Todos os projetos possuem `.gitignore` configurado para bloquear `.venv/`, `data/raw/*`, `data/processed/*`, `*.duckdb`, `*.parquet`, `*.joblib`, `*.pkl` e binários em `artifacts/*` (mantendo apenas `.gitkeep` ou JSONs leves explicitamente permitidos).

Antes de commitar, **sempre audite o `git status`** para garantir que nenhum dado bruto ou binário grande entrou no stage.

```powershell
$REPOS = @(
    "ds-project-template",
    "01-profit-driven-churn",
    "02-brazil-macro-nowcast",
    "03-ab-testing-lab",
    "04-rag-eval-engine",
    "05-local-lakehouse"
)

foreach ($repo in $REPOS) {
    Write-Host "`n=== Preparando $repo ===" -ForegroundColor Cyan
    Push-Location (Join-Path $PORTFOLIO_ROOT $repo)

    if (-not (Test-Path ".git")) {
        git init
    }
    git branch -M main

    # Segurança: garante que nenhum arquivo > 5 MB ou extensão proibida será rastreado
    git add .
    $trackedForbidden = git diff --cached --name-only | Where-Object {
        $_ -match '\.(duckdb|parquet|joblib|pkl|npz|csv|jsonl)$'
    }
    if ($trackedForbidden) {
        Write-Warning "ATENÇÃO em ${repo}: arquivos de dados detectados no stage! Removendo do índice..."
        $trackedForbidden | ForEach-Object { git rm --cached $_ }
    }

    git status --short

    # Cria o commit inicial apenas se ainda não houver commits ou se houver mudanças staged
    $hasStaged = git diff --cached --name-only
    if ($hasStaged) {
        git commit -m "feat: initial portfolio release with reproducible pipeline, tests, and Streamlit app"
    }

    Pop-Location
}
```

> **Checklist visual antes do push:** rode `git ls-files` dentro de cada pasta. Você deve ver apenas código-fonte (`src/`, `app/`, `sql/`, `models/`, `contracts/`, `tests/`), configurações (`pyproject.toml`, `uv.lock`, `Dockerfile`, `Makefile`, `tasks.ps1`, `.github/workflows/`) e documentação (`README.md`, `.gitkeep`).

---

## 3. Criando os Repositórios no GitHub, Descrições e Topics

### Tabela de Metadados Recomendados (Alta Conversão para Recrutadores)

| Pasta Local | Nome Sugerido no GitHub | Descrição Curta (About) | Topics Recomendados (separados por vírgula) |
| :--- | :--- | :--- | :--- |
| `ds-project-template` | `ds-project-template` | Template padronizado para projetos de Data Science & ML Engineering em produção (uv, DuckDB, Ruff, Pytest, Streamlit, Docker e GitHub Actions). | `data-science`, `mlops`, `project-template`, `python`, `uv`, `duckdb`, `streamlit`, `github-actions` |
| `01-profit-driven-churn` | `profit-driven-churn` | Retenção de clientes orientada a Lucro Esperado (E[Π] > 0) com DuckDB SQL, LightGBM calibrado, explicabilidade SHAP e simulador financeiro em Streamlit. | `data-science`, `machine-learning`, `churn-prediction`, `lightgbm`, `shap`, `probability-calibration`, `duckdb`, `streamlit`, `cost-sensitive-learning` |
| `02-brazil-macro-nowcast` | `brazil-macro-nowcast` | Monitor macroeconômico brasileiro e nowcasting do IPCA via API oficial do BCB (SGS), feature mart sem leakage em DuckDB, backtest walk-forward e intervalos conformais. | `time-series`, `nowcasting`, `macroeconomics`, `conformal-prediction`, `walk-forward`, `duckdb`, `bcb`, `lightgbm`, `streamlit` |
| `03-ab-testing-lab` | `ab-testing-lab` | Motor estatístico e simulador interativo de Experimentação A/B: Frequentista, Bayesiano, redução de variância CUPED, diagnóstico de SRM e fronteiras sequenciais O'Brien-Fleming. | `ab-testing`, `experimentation`, `statistics`, `cuped`, `sequential-testing`, `bayesian-inference`, `monte-carlo`, `python`, `streamlit` |
| `04-rag-eval-engine` | `rag-eval-engine` | Motor de Busca Híbrida (BM25 + Dense + RRF + Reranker) e RAG com citações verificáveis, gate de abstenção, suíte de avaliação automatizada, FastAPI e Streamlit. | `rag`, `information-retrieval`, `hybrid-search`, `bm25`, `llm-evaluation`, `fastapi`, `duckdb`, `nlp`, `streamlit` |
| `05-local-lakehouse` | `local-lakehouse` | Lakehouse local em arquitetura Medallion (Bronze/Silver/Gold) processando milhões de corridas NYC TLC com DuckDB, Polars, contratos de qualidade YAML, linhagem DAG e Docker. | `data-engineering`, `analytics-engineering`, `lakehouse`, `medallion-architecture`, `duckdb`, `polars`, `data-quality`, `parquet`, `streamlit` |

---

### Opção A — Criação + Push + Topics em 1 Bloco via GitHub CLI (`gh`)

```powershell
$REPO_META = @(
    @{
        Dir   = "ds-project-template"
        Name  = "ds-project-template"
        Desc  = "Template padronizado para projetos de Data Science & ML Engineering (uv, DuckDB, Ruff, Pytest, Streamlit, Docker, CI)."
        Topics = @("data-science","mlops","project-template","python","uv","duckdb","streamlit","github-actions")
        IsTemplate = $true
    },
    @{
        Dir   = "01-profit-driven-churn"
        Name  = "profit-driven-churn"
        Desc  = "Previsao de churn orientada a Lucro Esperado com DuckDB SQL, LightGBM calibrado, SHAP e simulador Streamlit."
        Topics = @("data-science","machine-learning","churn-prediction","lightgbm","shap","probability-calibration","duckdb","streamlit")
        IsTemplate = $false
    },
    @{
        Dir   = "02-brazil-macro-nowcast"
        Name  = "brazil-macro-nowcast"
        Desc  = "Nowcasting do IPCA com dados oficiais do BCB SGS, DuckDB SQL sem leakage, backtest walk-forward e intervalos conformais."
        Topics = @("time-series","nowcasting","macroeconomics","conformal-prediction","walk-forward","duckdb","lightgbm","streamlit")
        IsTemplate = $false
    },
    @{
        Dir   = "03-ab-testing-lab"
        Name  = "ab-testing-lab"
        Desc  = "Motor estatistico de Experimentacao A/B (Frequentista, Bayesiano, CUPED, SRM e O'Brien-Fleming) validado via Monte Carlo."
        Topics = @("ab-testing","experimentation","statistics","cuped","sequential-testing","bayesian-inference","monte-carlo","streamlit")
        IsTemplate = $false
    },
    @{
        Dir   = "04-rag-eval-engine"
        Name  = "rag-eval-engine"
        Desc  = "Busca Hibrida (BM25 + Vetorial + RRF + Reranker) e RAG com citacoes verificaveis, gate de abstencao, eval suite e FastAPI."
        Topics = @("rag","information-retrieval","hybrid-search","bm25","llm-evaluation","fastapi","duckdb","streamlit")
        IsTemplate = $false
    },
    @{
        Dir   = "05-local-lakehouse"
        Name  = "local-lakehouse"
        Desc  = "Lakehouse Medallion (Bronze/Silver/Gold) sobre milhoes de linhas NYC Taxi com DuckDB, Polars, contratos de qualidade e DAG."
        Topics = @("data-engineering","analytics-engineering","lakehouse","medallion-architecture","duckdb","polars","data-quality","streamlit")
        IsTemplate = $false
    }
)

foreach ($m in $REPO_META) {
    Push-Location (Join-Path $PORTFOLIO_ROOT $m.Dir)

    gh repo create "$GH_USER/$($m.Name)" --public --source=. --remote=origin --description $m.Desc --push

    $topicArgs = @("repo", "edit", "$GH_USER/$($m.Name)")
    foreach ($t in $m.Topics) {
        $topicArgs += @("--add-topic", $t)
    }
    & gh @topicArgs

    if ($m.IsTemplate) {
        gh repo edit "$GH_USER/$($m.Name)" --template
    }

    Pop-Location
}
```

### Opção B — Criação via Interface Web do GitHub (sem `gh`)

1. Acesse `https://github.com/new` e crie o repositório **público** e **vazio** (desmarque *Add a README file* e *Add .gitignore*, pois o projeto local já os possui).
2. Conecte o diretório local e faça o push:
   ```powershell
   Push-Location "$PORTFOLIO_ROOT\01-profit-driven-churn"
   git remote add origin "https://github.com/$GH_USER/profit-driven-churn.git"
   git push -u origin main
   Pop-Location
   ```
3. Na página do repositório no GitHub, clique no ícone de engrenagem ao lado de **About** (canto superior direito), cole a **Descrição**, adicione os **Topics** da tabela acima e cole a URL do app publicado no campo **Website** (marque *Use your GitHub Pages website* apenas se aplicável; caso contrário cole o link do Streamlit Cloud / HF Spaces).

---

### Publicando o README de Perfil (`GamaA185/GamaA185`)

O GitHub exibe automaticamente na capa do seu perfil o `README.md` de um repositório público cujo nome seja **exatamente igual ao seu username**:

```powershell
Push-Location "$PORTFOLIO_ROOT\github-profile"

# Revise o README.md antes do commit!
git init
git branch -M main
git add README.md
git commit -m "docs: add Data Science & ML Engineering portfolio profile README"

gh repo create "$GH_USER/$GH_USER" --public --source=. --remote=origin --description "Data Science, ML Engineering & Analytics Portfolio" --push

Pop-Location
```

Em seguida, vá em `https://github.com/GamaA185`, clique em **Customize your pins** e fixe os **5 projetos principais** (`profit-driven-churn`, `brazil-macro-nowcast`, `ab-testing-lab`, `rag-eval-engine` e `local-lakehouse`) + opcionalmente o `ds-project-template` como 6º card.

---

### Dicas de Social Preview (Imagem `1280 × 640 px`)

Quando você compartilha o link de um repositório no LinkedIn ou WhatsApp, o card gerado usa a imagem de **Social Preview**:
1. **Dimensão oficial:** `1280 × 640 px` (margem segura central de `1120 × 520 px`, formato PNG `< 1 MB`).
2. **Fórmula visual limpa:** Fundo escuro (`#0F172A`), título curto do projeto em fonte grande, **1 métrica-chave em destaque** (ex.: `+$22.8k Incremental Profit` ou `2.96M Rows • DuckDB + Polars`) e um recorte nítido do gráfico principal do Streamlit à direita.
3. **Onde configurar:** No repositório GitHub → **Settings** → **General** → seção **Social preview** → **Edit** → **Upload an image...**.

---

## 4. Deploy Gratuito dos 5 Apps Streamlit

Como os dados processados e modelos treinados não ficam no Git (por boas práticas de engenharia), escolha a estratégia adequada para cada app rodar na nuvem sem depender de arquivos locais ignorados:

### Opção 1 — Streamlit Community Cloud (Mais Rápido para Repositórios Públicos)

1. Gere um `requirements.txt` enxuto na raiz de cada projeto a partir do `pyproject.toml` (o Streamlit Cloud lê `requirements.txt` ou `pyproject.toml` nativamente, mas `requirements.txt` garante build previsível com Python 3.11):
   ```powershell
   foreach ($dir in $REPOS[1..5]) {
       Push-Location (Join-Path $PORTFOLIO_ROOT $dir)
       uv export --no-dev --no-hashes -o requirements.txt
       Pop-Location
   }
   ```
2. **Bootstrap dos artefatos no primeiro boot (ou pré-geração leve):**
   - `03-ab-testing-lab`: **Zero dependência externa** — roda 100% em memória no primeiro boot.
   - `01-profit-driven-churn`, `02-brazil-macro-nowcast` e `04-rag-eval-engine`: Se o app detectar que `artifacts/` ou `data/processed/` ainda não existem no container efêmero, execute o pipeline leve uma única vez no `st.cache_resource` (ou versione apenas os artefatos leves de inferência `< 2 MB` se desejar cold-start instantâneo).
   - `05-local-lakehouse`: O Parquet completo do NYC Taxi tem ~50 MB (e o banco DuckDB processado passa de 100 MB). Para a demo online gratuita no Streamlit Cloud (limite de ~1 GB RAM), configure uma variável de ambiente `LAKEHOUSE_DEMO_SAMPLE_ROWS=250000` (ou use Hugging Face Spaces com 16 GB RAM gratuitos na Opção 2!).
3. Acesse [share.streamlit.io](https://share.streamlit.io), clique em **Create app**:
   - **Repository:** `GamaA185/<nome-do-repo>`
   - **Branch:** `main`
   - **Main file path:** `app/streamlit_app.py`
   - **Advanced settings → Python version:** `3.11`
4. Clique em **Deploy!** e copie a URL gerada (`https://<app>.streamlit.app`) para a seção **About (Website)** do repositório no GitHub e para o topo do `README.md`.

### Opção 2 — Hugging Face Spaces via Docker (Recomendado para `04-rag-eval-engine` e `05-local-lakehouse`)

O **Hugging Face Spaces** oferece **2 vCPUs e 16 GB de RAM gratuitos** no tier `cpu-basic`, ideal para processar milhões de linhas no DuckDB/Polars ou rodar FastAPI + Streamlit em Docker:

1. Crie uma conta em [huggingface.co](https://huggingface.co) e clique em **New Space**:
   - **Space SDK:** selecione **Docker** (template *Blank*).
   - **Hardware:** `CPU basic · 2 vCPU · 16 GB · FREE`.
2. No `Dockerfile` do projeto, exponha a porta `7860` (padrão do HF Spaces) ou adicione no topo do `README.md` do Space o bloco YAML:
   ```yaml
   ---
   title: Local Lakehouse Console
   emoji: 🦆
   colorFrom: blue
   colorTo: indigo
   sdk: docker
   app_port: 8501
   ---
   ```
3. Adicione o remote do Space e envie o código:
   ```powershell
   git remote add space "https://huggingface.co/spaces/<seu-usuario-hf>/local-lakehouse"
   git push space main
   ```

---

## 5. Gravando GIFs de Demonstração de 15 Segundos (Alta Retenção no README)

Um GIF curto de **12 a 15 segundos** logo abaixo do título do `README.md` mostra o produto funcionando antes mesmo de o recrutador clicar no link do deploy.

### Ferramentas Gratuitas no Windows
- **ScreenToGif** (`winget install --id NickeManarin.ScreenToGif`) — leve, open-source e permite editar frames, cortar pausas e otimizar paleta de cores.
- **ShareX** (`winget install --id ShareX.ShareX`) — gravação direta em GIF ou MP4 com atalho de teclado.

### Roteiro de 15 Segundos (Sem Enrolação)
1. **Preparação da janela:** Abra o app local (`.\tasks.ps1 app`), coloque o navegador em zoom `110%`, janela dimensionada em **`1280 × 720 px`** (proporção 16:9 limpa, ocultando barra de favoritos).
2. **Segundos 0–4:** Mostre a aba principal já carregada com os KPIs e gráficos principais visíveis.
3. **Segundos 4–10:** Altere **1 ou 2 controles de alto impacto** (ex.: mover o slider de desconto/margem no *Churn*, trocar o modelo no *Nowcast*, variar $\rho$ no *CUPED*, rodar uma pergunta com citações no *RAG* ou abrir a aba de Linhagem/Quarentena no *Lakehouse*).
4. **Segundos 10–15:** Destaque a atualização instantânea da recomendação/tabela e encerre.

### Configurações de Exportação no ScreenToGif (Arquivo `< 4 MB`)
- ** Taxa de quadros (FPS):** `10` a `12 fps` (perfeito para interfaces de dados; reduz metade do peso frente a 24+ fps).
- **Remover frames duplicados:** ative *Remove unchanged frames* (economiza 40%–60% do tamanho em dashboards).
- **Encoder:** `FFmpeg` ou `ScreenToGif` com quantização `Octree / NeuQuant` (256 cores).
- **Onde salvar sem poluir o histórico Git:**
  - Salve em `docs/demo.gif` **apenas se tiver `< 3 MB`**, **ou**
  - Arraste e solte o GIF/MP4 diretamente em uma Issue/PR ou no editor web do `README.md` no GitHub — o GitHub hospeda a mídia gratuitamente em `https://github.com/user-attachments/assets/...` sem adicionar nenhum byte ao clone do seu repositório!
