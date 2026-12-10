# Modelo de Dados — Plataforma Modellame (PostgreSQL)

Este documento descreve o esquema relacional implementado em SQLAlchemy 2.0 para **PostgreSQL** (`psycopg[binary]`), atendendo integralmente ao **Capítulo VI — Registos de Segurança das MAPS** (art. 201.º do RT-SCIE, retenção mínima de **10 anos**), visualização **2D/3D** por andares/setores, página pública por QR Code, tickets para técnico local e gestão de laudos/termos de responsabilidade sem duplicação.

---

## 1. Convenções Gerais

- **Chaves primárias internas (`id`):** `UUID` v4 em todas as tabelas (`UUIDPrimaryKeyMixin`).
- **Identificadores do mundo real:**
  - `equipments.asset_code` — código físico do equipamento no estabelecimento (ex.: `EXT-001`, `RIA-02`, `SADI-DET-14`), único por edifício.
  - `equipments.serial_number` — número de série do fabricante.
  - `equipments.qr_code` e `equipments.public_token` — identificação para leitura no terreno e página pública sem dados sensíveis.
  - `safety_records.record_number` e `report_reference` — numeração legível e referência oficial do relatório.
- **Campos flexíveis (`JSONB`):** no PostgreSQL usam `JSONB` nativo (via `JSONType` em `app/core/database.py`), mantendo compatibilidade com SQLite em memória nos testes automatizados.
- **Retenção de 10 anos:** `safety_records` e `documents` utilizam `archived_at` (nunca devem ser apagados fisicamente).

---

## 2. Diagrama Entidade-Relacionamento (ER)

```mermaid
erDiagram
    entities ||--o{ buildings : "possui"
    entities ||--o{ users : "pertence"
    buildings ||--o{ floors : "tem andares"
    buildings ||--o{ zones : "tem setores"
    floors ||--o{ zones : "divide-se em"
    zones ||--o{ zones : "sub-setores"
    buildings ||--o{ safety_systems : "possui"
    safety_systems ||--o{ equipments : "contem"
    floors ||--o{ equipments : "localiza"
    zones ||--o{ equipments : "agrupa"
    equipments ||--o{ equipments : "componentes_SADI"

    maintenance_operations ||--o{ equipment_maintenance_plans : "define"
    equipments ||--o{ equipment_maintenance_plans : "segue"

    buildings ||--o{ safety_records : "regista (RS1-RS10)"
    safety_records ||--o{ safety_record_links : "encadeia (RS3->RS5)"
    safety_records ||--o| anomalies : "RS2/RS3 + ticket"
    safety_records ||--o{ maintenance_interventions : "RS4/RS5"
    equipments ||--o{ maintenance_interventions : "sofre"

    external_companies ||--o{ documents : "emite"
    documents ||--o{ safety_record_documents : "anexa_em"
    safety_records ||--o{ safety_record_documents : "possui"
    documents ||--o{ equipment_documents : "cobre"
    equipments ||--o{ equipment_documents : "coberto_por"

    equipment_maintenance_plans ||--o{ alerts : "gera"
```

---

## 3. Módulos e Tabelas Implementadas

### 3.1 Organização e Espacial 2D/3D (`app/modules/organizations/models.py`)
- **`entities`** — Empresas clientes da Modellame (multi-tenant).
- **`buildings`** — Edifícios/estabelecimentos, categoria de risco SCIE e modelo 3D geral (`model_3d_url`, `model_3d_format`, `model_3d_config`).
- **`floors`** — Andares do edifício com planta 2D (`plan_2d_url`, `plan_2d_width`, `plan_2d_height`) e `model_3d_url` opcional.
- **`zones`** — Setores/zonas (ex.: *Pediatria*, *Obstetrícia*, *Bloco Operatório*) com suporte a sub-setores (`parent_zone_id`), `polygon_2d` e `bounds_3d`.
- **`external_companies`** — Empresas de manutenção terceiras (com `anepc_registration`), entidades inspetoras e bombeiros.

### 3.2 Utilizadores e Perfis (`app/modules/users/models.py`)
- **`users`** — Perfis via `UserRole`: `ADMIN`, `SECURITY_MANAGER`, `LOCAL_TECHNICIAN`, `EMPLOYEE`, `CONSULTANT`, `MAINTENANCE_COMPANY`. *(Guest/Anônimo não requer conta.)*

### 3.3 Sistemas e Equipamentos (`app/modules/equipments/models.py`)
- **`safety_systems`** — Sistemas do edifício (`EXTINGUISHER`, `HOSE_REEL_RIA`, `SADI`, `TECHNICAL_INSTALLATION`, `OTHER`).
- **`equipments`** — Inventário com:
  - Identificadores reais: `asset_code`, `serial_number`, `qr_code`, `public_token`.
  - Hierarquia SADI: `parent_equipment_id` liga detetores/botoneiras/sirenes/baterias à Central SADI.
  - Posição espacial: `floor_id`, `zone_id`, `pos_2d_x`, `pos_2d_y`, `pos_3d_x`, `pos_3d_y`, `pos_3d_z`, `rotation_3d`, `model_3d_node_id`.

### 3.4 Planos de Manutenção (`app/modules/maintenance/models.py`)
- **`maintenance_operations`** — Operações e periodicidades **configuráveis** (ex.: NP 4413, NP EN 671-3, Nota Técnica n.º 12 ANEPC).
- **`equipment_maintenance_plans`** — Aplicação do plano por equipamento com `alert_days_before` (padrão `[60, 30, 15, 7, 0]`, cobrindo o alerta de **2 meses antes** e o período até o vencimento).

### 3.5 Documentos, Laudos e Termos de Responsabilidade (`app/modules/documents/models.py`)
- **`documents`** — Arquivo único para laudos técnicos (`TECHNICAL_REPORT`), termos de responsabilidade (`RESPONSIBILITY_TERM`), fotos de evidência e relatórios externos, com `sha256_hash`, dados do técnico/empresa emissora e `extracted_data` (`JSONB`) para extração automática de PDFs.

### 3.6 Registos de Segurança RS 1 a RS 10 (`app/modules/safety_records/models.py`)
- **`safety_records`** — Núcleo unificado dos 10 grupos (`RS1`..`RS10`) com todas as colunas oficiais do Capítulo VI (`report_reference`, `installation_name`, `started_at`, `ended_at`, `intervener_name`, `intervener_role`, `cost`, `observations`, `signature_rubric`, `signed_by_user_id`, `signed_at`, `floor_id`, `zone_id`) + suporte a reporte anônimo (`is_guest_report`, `reporter_name`, `reporter_contact`) + `details` (`JSONB`) para campos específicos de RS 1, 6, 7, 8, 9 e 10.
- **`safety_record_links`** — Encadeamento N:M entre RS (ex.: **RS 5** `RESOLVES` **RS 3**; **RS 1** `ORIGINATED_FROM` **RS 3**).
- **`anomalies`** — Especialização de **RS 2 / RS 3** com gravidade, duração da reparação e atribuição de ticket ao **Técnico de Manutenção Local** (`assigned_to_user_id`, `requires_external_company`).
- **`maintenance_interventions`** — Especialização de **RS 4 / RS 5** por equipamento e operação, com `result` e `is_validated` (regra MAPS: intervenção `PARTIAL` ou não validada não renova prazos automaticamente).
- **`safety_record_documents`** e **`equipment_documents`** — Tabelas N:M que permitem associar **1 único laudo ou termo de responsabilidade a vários registos e vários equipamentos sem duplicar o arquivo**.

### 3.7 Alertas e Auditoria (`app/modules/alerts/models.py`)
- **`alerts`** — Alertas ativos para o dashboard do gerente (60d, 30d, 15d, 7d, vencido, falta de informação, anomalia crítica).
- **`audit_logs`** — Trilha imutável de alterações (`old_values`, `new_values`, `user_id`, `created_at`).

---

## 4. Como Conectar ao PostgreSQL

1. Configure a `DATABASE_URL` no seu arquivo `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://USUARIO:SENHA@HOST:5432/NOME_DO_BANCO
   ```
2. Instale as dependências (já inclui `psycopg[binary]`):
   ```bash
   pip install -r requirements-dev.txt
   ```
3. Ao iniciar a aplicação (`uvicorn app.main:app --reload`), `init_db()` cria automaticamente todas as tabelas no PostgreSQL a partir dos modelos registrados em `app/modules/__init__.py`.
