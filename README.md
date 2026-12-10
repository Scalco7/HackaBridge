# HackaBridge

Plataforma online escalável desenvolvida em **Python** com **FastAPI**, organizada em uma arquitetura modular por domínio para facilitar o desenvolvimento paralelo em equipe durante o hackathon e evoluir com segurança para produção.

---

## Stack Principal

- **Python 3.11+**
- **FastAPI** — framework web assíncrono com documentação automática (OpenAPI/Swagger)
- **Pydantic v2 + Pydantic Settings** — validação de dados e configuração via `.env`
- **SQLAlchemy 2.0** — ORM pronto para SQLite (desenvolvimento rápido) e PostgreSQL (produção)
- **Pytest + HTTPX** — testes automatizados com banco em memória
- **Ruff** — linter e formatador ultrarrápido

---

## Estrutura do Projeto

```text
HackaBridge/
├── .env.example              # Modelo de variáveis de ambiente
├── .gitignore                # Arquivos ignorados pelo Git
├── ARCHITECTURE.md           # Instruções de arquitetura e regras para futuras alterações
├── BRAND_IDENTITY.md         # Identidade visual, paleta de cores, tipografia e diretrizes de UI
├── CONTRIBUTING.md           # Guia passo a passo para novos desenvolvedores
├── DATABASE_SCHEMA.md        # Modelo de dados relacional PostgreSQL (RS 1-10, 2D/3D, laudos)
├── pyproject.toml            # Configurações do projeto, Ruff e Pytest
├── requirements.txt          # Dependências de produção
├── requirements-dev.txt      # Dependências de desenvolvimento (testes + lint)
├── app/
│   ├── main.py               # Entrypoint da aplicação FastAPI (CORS, lifespan, handlers)
│   ├── api/
│   │   └── router.py         # Agregador central de rotas (/api/v1)
│   ├── core/
│   │   ├── config.py         # Configurações via .env
│   │   ├── database.py       # Engine, sessão e Base do SQLAlchemy
│   │   ├── exceptions.py     # Exceções padronizadas e handlers globais
│   │   └── logging.py        # Configuração de logs
│   ├── shared/
│   │   ├── dependencies.py   # Dependências compartilhadas (ex.: paginação)
│   │   └── schemas.py        # Schemas reutilizáveis (PaginatedResponse, MessageResponse)
│   └── modules/              # Módulos de domínio (cada feature fica isolada aqui)
│       ├── __init__.py       # Registro de modelos ORM
│       ├── health/           # Healthcheck (/api/v1/health)
│       └── items/            # Módulo template CRUD completo (referência para devs)
│           ├── models.py     # Tabela do banco (SQLAlchemy)
│           ├── schemas.py    # Validação de entrada/saída (Pydantic)
│           ├── repository.py # Queries no banco de dados
│           ├── service.py    # Regras de negócio
│           └── router.py     # Endpoints HTTP
└── tests/
    ├── conftest.py           # Fixtures (TestClient + banco SQLite em memória)
    ├── test_health.py        # Testes do healthcheck
    └── test_items.py         # Testes CRUD de exemplo
```

---

## Setup Rápido

### 1. Criar e ativar o ambiente virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instalar dependências

```bash
pip install -r requirements-dev.txt
```

### 3. Configurar variáveis de ambiente

Copie o arquivo `.env.example` para `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

### 4. Rodar o servidor em modo desenvolvimento

```bash
uvicorn app.main:app --reload
```

Acesse no navegador:
- **API Root:** http://127.0.0.1:8000/
- **Documentação Swagger (interativa):** http://127.0.0.1:8000/docs
- **Documentação ReDoc:** http://127.0.0.1:8000/redoc
- **Healthcheck:** http://127.0.0.1:8000/api/v1/health

---

## Testes e Qualidade de Código

```bash
# Rodar todos os testes
pytest

# Verificar erros de lint
ruff check .

# Formatar o código automaticamente
ruff format .
```

---

## Documentação para a Equipe

- **Novo no projeto?** Leia o [CONTRIBUTING.md](CONTRIBUTING.md) para aprender a criar novos módulos, rotas e trabalhar com Git sem conflitos.
- **Vai alterar a estrutura ou adicionar novas camadas?** Leia o [ARCHITECTURE.md](ARCHITECTURE.md) com as regras e convenções oficiais do projeto.
- **Vai desenvolver telas, componentes ou relatórios?** Siga o [BRAND_IDENTITY.md](BRAND_IDENTITY.md) com a identidade visual oficial da plataforma **modellame**.
- **Vai trabalhar com banco de dados ou criar endpoints de domínio?** Consulte o [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) com o diagrama ER e todas as tabelas PostgreSQL.
