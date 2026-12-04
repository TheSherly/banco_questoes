# FAPEC Questões

Aplicação local completa para estudo de provas de concursos da banca **FAPEC** (UFGD, UFMS e MPMS). O sistema extrai questões de PDFs de forma 100% determinística e offline (sem LLMs), armazena tudo em SQLite e oferece uma interface web minimalista com métricas de desempenho, revisão de erros e curadoria de questões.

---

## Como o sistema funciona

O fluxo é dividido em três camadas integradas:

1. **Extrator Determinístico Offline (Python):** lê o `data/manifest.json` e os PDFs locais de provas e gabaritos, segmenta cadernos multi-cargo (como o compilado da UFGD), lê o layout por faixas horizontais (`Y`) e colunas (`X`), decodifica fontes TrueType sem tabela `/ToUnicode`, recorta imagens/diagramas em 200 DPI, cruza cada questão com o **Gabarito Definitivo** do cargo exato, descarta questões anuladas (`*` / `ANULADA`) e popula o banco **SQLite** (`data/fapec_estudos.db`).
2. **API REST & Arquivos Estáticos (FastAPI):** expõe filtros por área, status da última tentativa (`inéditas`, `erradas`, `acertadas`), busca textual e embaralhamento; registra tentativas; calcula métricas temporais e por disciplina; permite reportar e corrigir questões; e serve os PNGs recortados (`/assets`) e PDFs originais (`/pdfs/...#page=N`).
3. **Interface Web (React + TypeScript + Tailwind + Framer Motion + Recharts):** navegação lateral retrátil com três telas (`Home`, `Desempenho`, `Problemas`), modo claro/escuro, zoom de imagens, abertura direta da página exata no PDF e atalhos de teclado (`A`–`E`, `Enter`, `←`, `→`, `P`, `R`).

---

## Arquitetura de Diretórios e Principais Funções

```text
banco_questoes/
├── pyproject.toml                  # Dependências Python (PyMuPDF, pdfplumber, FastAPI, pytest)
├── run.sh                          # Script único para subir API (:8000) e Vite (:5173)
├── planejamento.md                 # Documento de arquitetura e requisitos do projeto
├── config/
│   ├── topicos.yaml                # Normalização de áreas e regex para taguear tópicos
│   └── ufmg_ufgd_map.yaml          # Mapeamento de códigos/cargos para PDFs consolidados e provas
├── data/
│   ├── manifest.json               # Manifesto dos concursos e caminhos de prova/gabarito
│   ├── fapec_estudos.db            # Banco SQLite (tabelas questoes e tentativas)
│   ├── <concurso>/                 # Pastas locais contendo prova.pdf e gabarito.pdf
│   └── assets/images/              # PNGs de gráficos e diagramas recortados automaticamente
├── backend/
│   ├── main.py                     # Entrypoint FastAPI, CORS, rotas estáticas (/assets, /pdfs e SPA)
│   ├── database.py                 # Conexão SQLite (WAL), criação automática de tabelas e índices
│   ├── schemas.py                  # Contratos Pydantic de entrada e saída da API
│   ├── routers/
│   │   ├── questoes.py             # GET /api/areas, GET /api/questoes, responder e reportar problema
│   │   ├── desempenho.py           # GET /api/desempenho (evolução diária, por área e fila de erradas)
│   │   └── problemas.py            # GET /api/problemas e PUT /api/questoes/{id}/corrigir
│   └── extractor/
│       ├── run_extract.py          # Orquestrador CLI da carga inicial e validação de contagens
│       ├── font_decoder.py         # Decodificador TrueType (GID/glyf) para PDFs sem /ToUnicode
│       ├── ufmg_ufgd_splitter.py   # Segmentação de sub-cadernos em PDFs consolidados multi-cargo
│       ├── layout_reader.py        # Leitura por faixas horizontais (Y), colunas (X) e banners de área
│       ├── parser.py               # Extração de enunciados, textos de apoio, alternativas A–E e tópicos
│       ├── image_cropper.py        # Detecção e recorte em 200 DPI de imagens e desenhos vetoriais
│       └── gabarito_parser.py      # Ancoragem por cargo/código no Anexo I e descarte de anuladas
├── frontend/
│   ├── vite.config.ts              # Build Vite (assets em /static) e proxy local para o FastAPI
│   └── src/
│       ├── App.tsx                 # Shell principal, tema claro/escuro e contadores globais
│       ├── api/client.ts           # Cliente HTTP tipado e helpers de URL para /assets e /pdfs
│       ├── components/
│       │   ├── Sidebar.tsx         # Navegação lateral retrátil (Home, Desempenho, Problemas)
│       │   ├── SearchFilterBar.tsx # Filtros de área, status, busca textual e embaralhamento
│       │   ├── QuestionCard.tsx    # Cartão da questão, texto de apoio, zoom de imagem e atalhos
│       │   └── ReportModal.tsx     # Modal rápido para sinalizar defeitos para curadoria
│       └── pages/
│           ├── HomePage.tsx        # Fila de resolução e controle de atalhos de teclado
│           ├── DesempenhoPage.tsx  # KPIs, gráfico temporal (Recharts) e atalho para erradas
│           └── ProblemasPage.tsx   # Fila de pendências com editor inline e link para o PDF
├── tests/
│   └── test_api.py                 # Testes automatizados da API, fila de erradas e arquivos estáticos
└── .agents/skills/frontend-design/ # Diretrizes visuais aplicadas na construção da interface
```

---

## Como Executar

```bash
# 1. Iniciar API FastAPI (:8000) e interface Vite (:5173)
./run.sh

# 2. (Opcional) Reexecutar a extração determinística sobre os PDFs em data/
./.venv/bin/python -m backend.extractor.run_extract --reset

# 3. (Opcional) Rodar a suíte de testes automatizados
./.venv/bin/pytest -v
```

* **Interface Web (Dev):** http://127.0.0.1:5173
* **App compilado + API (porta única):** http://127.0.0.1:8000
* **Documentação OpenAPI:** http://127.0.0.1:8000/docs
