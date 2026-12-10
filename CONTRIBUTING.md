# Guia para Novos Desenvolvedores (CONTRIBUTING)

Bem-vindo(a) ao **HackaBridge**! Este guia explica exatamente como trabalhar no projeto em equipe de forma rápida, organizada e com o mínimo de conflitos de merge.

---

## 1. Filosofia do Projeto: Um Módulo por Domínio

Como a plataforma terá **muitas rotas e várias pessoas programando ao mesmo tempo**, não colocamos todas as rotas em um único arquivo. Cada área funcional (ex.: `users`, `auth`, `projects`, `events`, `chat`, `teams`) vive em sua própria pasta dentro de `app/modules/`.

```text
app/modules/
├── health/
├── items/        <-- Use este módulo como TEMPLATE!
├── users/        <-- (exemplo) Dev A trabalha aqui
├── projects/     <-- (exemplo) Dev B trabalha aqui
└── events/       <-- (exemplo) Dev C trabalha aqui
```

Assim, cada desenvolvedor trabalha na sua própria pasta e **só precisa tocar em 2 arquivos compartilhados** no final para plugar o módulo:
1. `app/api/router.py` (para registrar as rotas)
2. `app/modules/__init__.py` (se o módulo criar novas tabelas no banco)

---

## 2. Passo a Passo: Como Criar um Novo Módulo e Novas Rotas

Suponha que você vai criar o módulo de **usuários** (`users`).

### Passo 1: Crie a pasta do módulo
Crie `app/modules/users/` com os seguintes arquivos (você pode copiar `app/modules/items/` como ponto de partida):

- `__init__.py` — descrição breve do módulo
- `models.py` — tabelas do banco (SQLAlchemy, herdando de `Base`)
- `schemas.py` — modelos Pydantic para entrada (`UserCreate`, `UserUpdate`) e saída (`UserResponse`)
- `repository.py` — funções/métodos de acesso ao banco (`SELECT`, `INSERT`, `UPDATE`, `DELETE`)
- `service.py` — regras de negócio, validações e lançamento de exceções (`NotFoundError`, `ConflictError`, etc.)
- `router.py` — definição das rotas HTTP com `APIRouter(prefix="/users", tags=["Users"])`

> **Dica:** Se um módulo for simples e não tiver banco de dados (ex.: integração com API externa ou utilitário), você não precisa criar `models.py` nem `repository.py`. Mantenha apenas `router.py`, `schemas.py` e `service.py`.

### Passo 2: Registre o modelo no banco (se tiver `models.py`)
Em `app/modules/__init__.py`, adicione o import do seu modelo:

```python
from app.modules.items.models import Item  # noqa: F401
from app.modules.users.models import User  # noqa: F401
```

### Passo 3: Registre o router na API
Em `app/api/router.py`, importe e adicione o seu router:

```python
from app.modules.health.router import router as health_router
from app.modules.items.router import router as items_router
from app.modules.users.router import router as users_router

api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(items_router)
api_router.include_router(users_router)
```

Pronto! Suas rotas já estarão disponíveis em `/api/v1/users` e documentadas automaticamente em `/docs`.

### Passo 4: Escreva testes básicos
Crie `tests/test_users.py` usando a fixture `client` (veja `tests/test_items.py` como exemplo) e rode:

```bash
pytest
```

---

## 3. Regras de Ouro de Cada Camada

| Camada | Arquivo | O que PODE fazer | O que NÃO deve fazer |
| :--- | :--- | :--- | :--- |
| **Router** | `router.py` | Receber parâmetros HTTP, validar via Pydantic, chamar `Service`, retornar `Schema` e status HTTP. | Escrever queries SQL ou colocar regras de negócio complexas. |
| **Service** | `service.py` | Regras de negócio, validações de domínio, chamar `Repository` ou serviços de outros módulos, lançar exceções de `app.core.exceptions`. | Retornar objetos `JSONResponse` ou importar `Request`/`Response` do FastAPI. |
| **Repository** | `repository.py` | Consultas e operações no banco com SQLAlchemy (`Session`). | Lançar `HTTPException` ou conter regras de negócio. |
| **Schemas** | `schemas.py` | Definir contratos de entrada/saída com Pydantic (`Field`, validações de formato). | Acessar banco de dados. |
| **Models** | `models.py` | Definir colunas, tipos e relacionamentos das tabelas SQLAlchemy. | Conter lógica de HTTP ou serialização JSON. |

---

## 4. Convenções de Nomenclatura

- **Pastas e arquivos:** `snake_case` em inglês (ex.: `app/modules/user_profiles/router.py`).
- **Rotas HTTP (URLs):** plural e `kebab-case` (ex.: `/api/v1/user-profiles`, `/api/v1/hackathons/{hackathon_id}/teams`).
- **Classes:** `PascalCase` (`UserService`, `UserCreate`, `UserResponse`).
- **Funções e variáveis:** `snake_case` (`create_user`, `get_by_email`).
- **Tags do Swagger:** Nome legível da área (`tags=["Users"]`, `tags=["Projects"]`), para manter `/docs` organizado mesmo com dezenas de rotas.
- **Type Hints:** Sempre tipar parâmetros e retornos das funções.

---

## 5. Fluxo de Trabalho com Git (Sem Dor de Cabeça)

Para evitar quebrar a branch `main` durante o hackathon:

1. **Sempre atualize antes de começar:**
   ```bash
   git checkout main
   git pull origin main
   ```
2. **Crie uma branch para sua tarefa:**
   - Nova feature: `git checkout -b feat/modulo-users`
   - Correção de bug: `git checkout -b fix/validacao-email`
   - Documentação/estrutura: `git checkout -b docs/atualizar-readme`
3. **Faça commits pequenos e claros:**
   ```bash
   git commit -m "feat(users): adiciona endpoints CRUD de usuarios"
   ```
4. **Rode lint e testes antes de subir:**
   ```bash
   ruff check .
   ruff format --check .
   pytest
   ```
5. **Abra um Pull Request (PR)** para a `main` com um resumo curto do que foi feito e quais rotas foram adicionadas.

---

## 6. Checklist Rápido Antes do Pull Request

- [ ] Meu código está isolado dentro de `app/modules/<meu_modulo>/`?
- [ ] Não deixei senhas, tokens ou arquivo `.env` commitados?
- [ ] Se criei nova variável de ambiente, adicionei no `.env.example` e em `app/core/config.py`?
- [ ] Testei os endpoints no `/docs` (Swagger)?
- [ ] `ruff check .` e `pytest` passaram sem erros?
