# Arquitetura e Instruções para Futuras Alterações (ARCHITECTURE)

Este documento define as decisões arquiteturais do **HackaBridge** e serve como referência obrigatória para futuras alterações feitas por desenvolvedores ou assistentes de IA.

---

## 1. Visão Geral da Arquitetura

O projeto adota uma **Arquitetura Modular por Domínio (Modular Monolith / Vertical Slices)** com camadas internas bem definidas:

```text
HTTP Request
     │
     ▼
app/main.py (CORS, Middleware, Exception Handlers)
     │
     ▼
app/api/router.py (Versionamento /api/v1 + Agregação de módulos)
     │
     ▼
app/modules/<dominio>/router.py      ← Camada HTTP (FastAPI + Pydantic)
     │
     ▼
app/modules/<dominio>/service.py     ← Regras de Negócio e Orquestração
     │
     ▼
app/modules/<dominio>/repository.py  ← Acesso a Dados (SQLAlchemy)
     │
     ▼
app/modules/<dominio>/models.py      ← Tabelas ORM (Banco de Dados)
```

### Por que essa estrutura?
1. **Escalabilidade de código e de equipe:** adicionar 50 novas rotas significa adicionar novos módulos em `app/modules/`, mantendo `app/main.py` limpo e constante.
2. **Baixo conflito de Git:** desenvolvedores raramente editam os mesmos arquivos.
3. **Manutenibilidade:** tudo relacionado a um recurso (modelo, schema, query, regra e rota) está na mesma pasta.
4. **Pronto para crescer:** se no futuro um módulo precisar virar um microsserviço separado, ele já está desacoplado.

---

## 2. Regras para Futuras Alterações

### 2.1 Comunicação Entre Módulos
- **Permitido:** Um `service.py` do módulo A importar o `service.py` (ou `schemas.py`) do módulo B.
- **Evitar:** O módulo A importar diretamente o `repository.py` ou fazer queries diretas nas tabelas internas do módulo B. Respeite as fronteiras do módulo!
- **Código compartilhado:** Se algo for usado por 3 ou mais módulos (ex.: helpers de data, paginação, upload de arquivos, schemas genéricos), mova para `app/shared/`.

### 2.2 Tratamento de Erros Padronizado
Nunca retorne dicionários de erro ad-hoc em cada rota. Use sempre as exceções em `app/core/exceptions.py`:
- `NotFoundError` (404)
- `ConflictError` (409)
- `UnauthorizedError` (401)
- `ForbiddenError` (403)
- `AppException` (400 ou status customizado)

Todas essas exceções são capturadas pelo handler global e retornam o JSON padronizado:
```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Item com id=99 não encontrado."
  }
}
```

### 2.3 Configurações e Variáveis de Ambiente
- Nunca use `os.getenv(...)` espalhado pelos módulos.
- Sempre adicione novas configurações na classe `Settings` em `app/core/config.py` e documente um valor de exemplo em `.env.example`.
- Consuma via `from app.core.config import settings`.

### 2.4 Versionamento de API
- Todas as rotas de negócio ficam sob `settings.API_V1_PREFIX` (`/api/v1`).
- Caso haja mudanças incompatíveis (breaking changes) no futuro, crie `app/api/router_v2.py` e monte em `/api/v2` dentro de `app/main.py`, preservando a v1 intacta.

### 2.5 Evolução do Banco de Dados
- **Fase Hackathon (atual):** SQLite (`sqlite:///./hackabridge.db`) com criação automática de tabelas via `init_db()` no startup.
- **Fase Produção / Escalada:**
  1. Troque `DATABASE_URL` no `.env` para PostgreSQL (ex.: `postgresql+psycopg://...`) e adicione o driver (`psycopg[binary]`) ao `requirements.txt`.
  2. Introduza **Alembic** para migrations versionadas (apontando `target_metadata = Base.metadata` com `import app.modules`).

### 2.6 Autenticação e Autorização (Próximo Passo Recomendado)
Quando a plataforma precisar de login/JWT:
1. Crie utilitários de hash de senha e JWT em `app/core/security.py`.
2. Crie o módulo `app/modules/auth/` (rotas `/auth/login`, `/auth/register`, `/auth/me`).
3. Crie uma dependência reutilizável `get_current_user` em `app/shared/dependencies.py` (ou `app/modules/auth/dependencies.py`) para proteger rotas com `Depends(get_current_user)`.

### 2.7 Serviços Externos e Integrações (IA, Pagamentos, E-mail, Storage)
- Crie uma pasta `app/integrations/` (ex.: `app/integrations/openai_client.py`, `app/integrations/storage.py`) para clientes HTTP/SDKs de terceiros, mantendo os módulos de domínio desacoplados da biblioteca externa.

---

## 3. Instruções para Assistentes de IA (Agents / Copilots)

Ao gerar ou modificar código neste repositório, siga estritamente estas diretrizes:
1. **Sempre** crie novos recursos dentro de `app/modules/<nome>/` seguindo o padrão de `app/modules/items/`.
2. **Nunca** coloque lógica de negócio em `router.py` nem queries SQL fora de `repository.py`.
3. **Sempre** registre novos routers em `app/api/router.py` e novos modelos ORM em `app/modules/__init__.py`.
4. **Sempre** adicione ou atualize testes em `tests/` ao criar ou alterar endpoints.
5. **Sempre** mantenha tipagem estática (type hints do Python 3.11+, ex.: `list[str]`, `Item | None`) e compatibilidade com `ruff check .`.
