"""Script idempotente para popular o banco de dados com um cenário completo de demonstração para o júri.

Cria:
- Entidade, Edifício (2 pisos com plantas 2D e coordenadas compatíveis com o modelo 3D), zonas e utilizadores;
- 26 equipamentos SCIE (extintores, carretéis, central SADI, portas corta-fogo) com estados variados;
- Planos de manutenção (em dia, a vencer em <60 dias, por registar);
- Registos de Segurança completos em todos os grupos (RS 1 a RS 10) para histórico e relatório oficial;
- 1 tarefa pendente de laudo dos bombeiros (RS 8) para demonstrar o fluxo ao vivo na Visão Geral;
- Documentos PDF reais (com integridade SHA-256) arquivados em `uploads/documents/` e vinculados;
- Alertas ativos no sino do cabeçalho.

Uso:
    python -m scripts.seed_jury_demo
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import uuid

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.documents.models import Document, DocumentType, ExtractionStatus
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.maintenance.models import (
    EquipmentMaintenancePlan,
    MaintenanceOperation,
    PlanStatus,
)
from app.modules.organizations.models import Building, Entity, ExternalCompany, Floor, Zone
from app.modules.organizations.repository import AnepcCompanyRepository
from app.modules.safety_records.models import (
    Anomaly,
    AnomalySeverity,
    DocumentRole,
    EquipmentDocument,
    InterventionResult,
    MaintenanceIntervention,
    RecordLinkType,
    RecordStatus,
    RSGroup,
    SafetyRecord,
    SafetyRecordDocument,
    SafetyRecordLink,
)
from app.modules.users.models import User, UserRole
from scripts.seed_scie_map_demo import EQUIPMENT_ROWS, STATUS_BY_CODE, SYSTEM_NAMES


def _build_minimal_pdf(title: str, body_lines: list[str]) -> bytes:
    """Gera um ficheiro PDF válido e leve (sem dependências externas) para downloads reais na demo."""
    safe_title = title.encode("latin-1", "replace").decode("latin-1").replace("(", "[").replace(")", "]")
    safe_lines = [
        line.encode("latin-1", "replace").decode("latin-1").replace("(", "[").replace(")", "]")
        for line in body_lines
    ]
    stream_cmds = [
        "BT",
        "/F1 14 Tf",
        "50 760 Td",
        f"({safe_title}) Tj",
        "/F1 10 Tf",
        "0 -26 Td",
    ]
    for line in safe_lines:
        stream_cmds.append(f"({line}) Tj")
        stream_cmds.append("0 -16 Td")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream endobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(pdf)


def _plan_status(due_date: date | None) -> PlanStatus:
    if due_date is None:
        return PlanStatus.MISSING_INFO
    today = date.today()
    if due_date < today:
        return PlanStatus.OVERDUE
    if due_date <= today + timedelta(days=60):
        return PlanStatus.DUE_SOON
    return PlanStatus.UP_TO_DATE


def _ensure_pdf_document(
    db,
    *,
    entity_id: uuid.UUID,
    building_id: uuid.UUID,
    company_id: uuid.UUID | None,
    doc_type: DocumentType,
    reference: str,
    title: str,
    file_name: str,
    issued_at: date,
    valid_until: date | None,
    issuer: str,
    equipment_codes: list[str],
    summary: str,
    pdf_lines: list[str],
) -> Document:
    existing = db.scalar(
        select(Document).where(
            Document.building_id == building_id,
            Document.document_reference == reference,
        )
    )
    if existing:
        return existing

    uploads_dir = Path(settings.UPLOADS_DIR).resolve() / "documents"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    doc_id = uuid.uuid4()
    pdf_bytes = _build_minimal_pdf(title, pdf_lines)
    file_path = uploads_dir / f"{doc_id}.pdf"
    file_path.write_bytes(pdf_bytes)

    doc = Document(
        id=doc_id,
        entity_id=entity_id,
        building_id=building_id,
        document_type=doc_type,
        document_reference=reference,
        title=title,
        file_name=file_name,
        file_path=str(file_path),
        mime_type="application/pdf",
        file_size_bytes=len(pdf_bytes),
        sha256_hash=hashlib.sha256(pdf_bytes).hexdigest(),
        issued_at=issued_at,
        valid_until=valid_until,
        issuer_company_id=company_id,
        issuer_technician_name=issuer,
        extraction_status=ExtractionStatus.REVIEWED,
        extracted_data={
            "source": "seed_jury_demo",
            "issuer": issuer,
            "summary": summary,
            "equipment_codes": equipment_codes,
        },
    )
    db.add(doc)
    db.flush()
    return doc


def seed_jury_demo() -> None:
    """Popula a base de dados com um cenário rico e coerente para demonstração ao júri."""
    init_db()
    db = SessionLocal()
    now = datetime.now(timezone.utc)

    try:
        # 1. Entidade e Edifício principal
        entity = db.scalar(select(Entity).where(Entity.tax_id == "509999000"))
        if not entity:
            entity = Entity(
                name="SOTER · Centro Empresarial Atlântico",
                tax_id="509999000",
                address="Av. Sá Carneiro, 140 · 5300-252 Bragança",
                contact_email="seguranca@soter-demo.pt",
            )
            db.add(entity)
            db.flush()

        building = db.scalar(
            select(Building).where(Building.entity_id == entity.id, Building.code == "JURY-01")
        )
        if not building:
            building = Building(
                entity_id=entity.id,
                code="JURY-01",
                name="Edifício Atlântico — Sede SCIE",
                address="Av. Sá Carneiro, 140 · Bragança",
                risk_category="2.ª Categoria",
                safety_delegate_name="Mariana Silva",
            )
            db.add(building)
            db.flush()

        # 2. Utilizadores (Gestor, Técnico Local, Funcionário)
        users_spec = [
            ("mariana.silva@soter-demo.pt", "Mariana Silva", UserRole.SECURITY_MANAGER),
            ("carlos.mendes@soter-demo.pt", "Carlos Mendes", UserRole.LOCAL_TECHNICIAN),
            ("ana.rodrigues@soter-demo.pt", "Ana Rodrigues", UserRole.EMPLOYEE),
        ]
        users_by_email: dict[str, User] = {}
        for email, name, role in users_spec:
            user = db.scalar(select(User).where(User.email == email))
            if not user:
                user = User(
                    entity_id=entity.id,
                    building_id=building.id,
                    email=email,
                    name=name,
                    password_hash="demo-seed-hash",
                    role=role,
                )
                db.add(user)
                db.flush()
            users_by_email[email] = user

        manager = users_by_email["mariana.silva@soter-demo.pt"]
        tech = users_by_email["carlos.mendes@soter-demo.pt"]

        # 3. Empresas externas certificadas (ANEPC — Região de Bragança) e Bombeiros
        AnepcCompanyRepository(db).ensure_braganca_certified_companies()
        companies_spec = [
            ("508888111", "SegurFogo Manutenções, Lda.", "ANEPC-4413"),
            ("507777222", "Rui Extintores & Sistemas, Lda.", "ANEPC-2981"),
            ("501112233", "Bombeiros Voluntários de Bragança", None),
        ]
        companies: dict[str, ExternalCompany] = {}
        for tax_id, name, anepc in companies_spec:
            comp = db.scalar(select(ExternalCompany).where(ExternalCompany.tax_id == tax_id))
            if not comp:
                comp = ExternalCompany(name=name, tax_id=tax_id, anepc_registration=anepc)
                db.add(comp)
                db.flush()
            companies[tax_id] = comp

        segurfogo = companies["508888111"]
        rui_ext = companies["507777222"]
        bombeiros = companies["501112233"]

        # 4. Pisos (compatíveis com /static/maps/piso-1.png e piso-2.png + modelo 3D)
        floors: dict[int, Floor] = {}
        for level, plan_url in ((1, "/static/maps/piso-1.png"), (2, "/static/maps/piso-2.png")):
            floor = db.scalar(
                select(Floor).where(Floor.building_id == building.id, Floor.level_number == level)
            )
            if not floor:
                floor = Floor(
                    building_id=building.id,
                    name=f"Piso {level}",
                    level_number=level,
                    elevation_meters=(level - 1) * 3.2,
                )
                db.add(floor)
                db.flush()
            floor.plan_2d_url = plan_url
            floor.plan_2d_width = 28
            floor.plan_2d_height = 26
            floors[level] = floor

        # 5. Zonas / Setores
        zones_spec = [
            (1, "HALL", "Hall de Entrada e Receção"),
            (1, "OPS1", "Open Space 1"),
            (1, "SERV", "Sala de Servidores"),
            (1, "COPA", "Copa / Refeitório"),
            (2, "COR2", "Corredor Principal P2"),
            (2, "OPS2", "Open Space 2"),
        ]
        zones: dict[str, Zone] = {}
        for level, code, name in zones_spec:
            zone = db.scalar(
                select(Zone).where(Zone.building_id == building.id, Zone.code == code)
            )
            if not zone:
                zone = Zone(
                    building_id=building.id,
                    floor_id=floors[level].id,
                    code=code,
                    name=name,
                )
                db.add(zone)
                db.flush()
            zones[code] = zone

        # 6. Sistemas de segurança e operações de manutenção oficiais
        op_specs = {
            SystemType.EXTINGUISHER: ("Manutenção Anual de Extintores", 365, "NP 4413"),
            SystemType.HOSE_REEL_RIA: ("Verificação Anual de Carretéis (RIA)", 365, "NP EN 671-3"),
            SystemType.SADI: ("Inspeção Semestral da Central SADI", 180, "Nota Técnica n.º 12 ANEPC"),
            SystemType.TECHNICAL_INSTALLATION: ("Verificação de Portas Corta-Fogo", 365, "RT-SCIE Art. 201.º"),
            SystemType.OTHER: ("Inspeção de Sistema de Extinção Automática", 365, "EN 15004"),
        }
        systems: dict[SystemType, SafetySystem] = {}
        operations: dict[SystemType, MaintenanceOperation] = {}
        for sys_type, sys_name in SYSTEM_NAMES.items():
            system = db.scalar(
                select(SafetySystem).where(
                    SafetySystem.building_id == building.id,
                    SafetySystem.system_type == sys_type,
                )
            )
            if not system:
                system = SafetySystem(
                    building_id=building.id,
                    system_type=sys_type,
                    name=sys_name,
                )
                db.add(system)
                db.flush()
            systems[sys_type] = system

            op_name, periodicity, ref = op_specs[sys_type]
            operation = db.scalar(
                select(MaintenanceOperation).where(
                    MaintenanceOperation.system_type == sys_type,
                    MaintenanceOperation.name == op_name,
                )
            )
            if not operation:
                operation = MaintenanceOperation(
                    system_type=sys_type,
                    name=op_name,
                    default_periodicity_days=periodicity,
                    technical_reference=ref,
                    is_mandatory=True,
                )
                db.add(operation)
                db.flush()
            operations[sys_type] = operation

        # 7. Equipamentos (26 itens da planta 2D/3D com QR Code e marca/modelo realistas)
        equipments_by_code: dict[str, Equipment] = {}
        for (
            code,
            name,
            sys_type,
            level,
            x,
            y,
            st,
            last_str,
            due_str,
            location,
        ) in EQUIPMENT_ROWS:
            eq = db.scalar(
                select(Equipment).where(
                    Equipment.building_id == building.id,
                    Equipment.asset_code == code,
                )
            )
            qr = f"QR-{code}"
            existing_qr = db.scalar(select(Equipment).where(Equipment.qr_code == qr))
            if existing_qr and (not eq or existing_qr.id != eq.id):
                qr = f"QR-JURY-{code}"

            if not eq:
                eq = Equipment(
                    building_id=building.id,
                    system_id=systems[sys_type].id,
                    asset_code=code,
                    qr_code=qr,
                    equipment_type=name,
                )
                db.add(eq)
                db.flush()

            eq.system_id = systems[sys_type].id
            eq.floor_id = floors[level].id
            eq.zone_id = (
                zones["SERV"].id
                if "servidor" in location.lower()
                else zones["COPA"].id
                if "copa" in location.lower()
                else zones["HALL"].id
                if "receção" in location.lower() or "hall" in location.lower()
                else zones["OPS1"].id
                if level == 1
                else zones["OPS2"].id
            )
            eq.equipment_type = name
            eq.brand = "ExtinPro" if sys_type == SystemType.EXTINGUISHER else "HidroSafe" if sys_type == SystemType.HOSE_REEL_RIA else "DetecFire"
            eq.model = f"{sys_type.value[:3]}-2026"
            eq.serial_number = f"SN-2026-{code}"
            eq.location_description = location
            eq.pos_2d_x = x
            eq.pos_2d_y = y
            eq.status = STATUS_BY_CODE[st]
            eq.last_maintenance_date = date.fromisoformat(last_str) if last_str else None
            eq.next_maintenance_date = date.fromisoformat(due_str) if due_str else None
            equipments_by_code[code] = eq

            plan = db.scalar(
                select(EquipmentMaintenancePlan).where(
                    EquipmentMaintenancePlan.equipment_id == eq.id,
                    EquipmentMaintenancePlan.operation_id == operations[sys_type].id,
                )
            )
            if not plan:
                plan = EquipmentMaintenancePlan(
                    equipment_id=eq.id,
                    operation_id=operations[sys_type].id,
                    alert_days_before=[60, 30, 15, 7, 0],
                )
                db.add(plan)
            plan.next_due_date = date.fromisoformat(due_str) if due_str else None
            plan.status = _plan_status(plan.next_due_date)

        # 8. Documentos PDF reais (arquivo documental + anexos do relatório)
        doc_ext_laudo = _ensure_pdf_document(
            db,
            entity_id=entity.id,
            building_id=building.id,
            company_id=rui_ext.id,
            doc_type=DocumentType.TECHNICAL_REPORT,
            reference="LAUDO-EXT-2026-014",
            title="Laudo Técnico Anual — Rede de Extintores (NP 4413)",
            file_name="laudo-extintores-2026.pdf",
            issued_at=date(2026, 3, 12),
            valid_until=date(2027, 3, 12),
            issuer="Rui Extintores & Sistemas, Lda.",
            equipment_codes=["EXT-01", "EXT-02", "EXT-04", "EXT-05", "EXT-06", "EXT-07", "EXT-08", "EXT-09"],
            summary="Inspeção anual conforme NP 4413 concluída com selagem e verificação de carga.",
            pdf_lines=[
                "Entidade: SOTER - Centro Empresarial Atlantico",
                "Empresa Executora: Rui Extintores & Sistemas, Lda. (ANEPC-2981)",
                "Referencia: LAUDO-EXT-2026-014 | Data: 12/03/2026",
                "Equipamentos: EXT-01, EXT-02, EXT-04, EXT-05, EXT-06, EXT-07, EXT-08, EXT-09",
                "Resultado: Aprovado em conformidade com a norma NP 4413.",
            ],
        )
        doc_ext_termo = _ensure_pdf_document(
            db,
            entity_id=entity.id,
            building_id=building.id,
            company_id=rui_ext.id,
            doc_type=DocumentType.RESPONSIBILITY_TERM,
            reference="TR-EXT-2026-014",
            title="Declaração de Responsabilidade — Manutenção de Extintores 2026",
            file_name="termo-responsabilidade-extintores-2026.pdf",
            issued_at=date(2026, 3, 12),
            valid_until=date(2027, 3, 12),
            issuer="Rui Extintores & Sistemas, Lda.",
            equipment_codes=["EXT-01", "EXT-02", "EXT-04", "EXT-05", "EXT-06", "EXT-07", "EXT-08", "EXT-09"],
            summary="Termo de responsabilidade técnica emitido pela empresa certificada ANEPC-2981.",
            pdf_lines=[
                "DECLARACAO DE RESPONSABILIDADE SCIE",
                "Empresa: Rui Extintores & Sistemas, Lda. (Registo ANEPC-2981)",
                "Declaramos conformidade operacional da rede de extintores ate 12/03/2027.",
            ],
        )
        doc_ria_laudo = _ensure_pdf_document(
            db,
            entity_id=entity.id,
            building_id=building.id,
            company_id=segurfogo.id,
            doc_type=DocumentType.TECHNICAL_REPORT,
            reference="LAUDO-RIA-2026-021",
            title="Relatório de Ensaio — Carretéis de Incêndio (NP EN 671-3)",
            file_name="laudo-carreteis-2026.pdf",
            issued_at=date(2026, 4, 20),
            valid_until=date(2027, 4, 20),
            issuer="SegurFogo Manutenções, Lda.",
            equipment_codes=["CAR-01", "CAR-02", "CAR-03", "CAR-04"],
            summary="Verificação de caudal, estanquidade das mangueiras e válvulas nos 4 carretéis.",
            pdf_lines=[
                "Relatorio de Ensaio de Carreteis (RIA)",
                "Empresa: SegurFogo Manutencoes, Lda. (ANEPC-4413)",
                "Equipamentos: CAR-01, CAR-02, CAR-03, CAR-04 | Resultado: Conforme.",
            ],
        )
        doc_inspecao = _ensure_pdf_document(
            db,
            entity_id=entity.id,
            building_id=building.id,
            company_id=None,
            doc_type=DocumentType.INSPECTION_REPORT,
            reference="ANEPC-INSP-2026-08",
            title="Relatório de Inspeção Regular SCIE — 2.ª Categoria",
            file_name="inspecao-regular-anepc-2026.pdf",
            issued_at=date(2026, 5, 18),
            valid_until=date(2028, 5, 18),
            issuer="ANEPC · Comando Sub-Regional de Terras de Trás-os-Montes",
            equipment_codes=[],
            summary="Inspeção regular favorável às medidas de autoproteção e meios de primeira intervenção.",
            pdf_lines=[
                "Relatorio de Inspecao Regular SCIE",
                "Estabelecimento: Edificio Atlantico - Sede SCIE (2.a Categoria)",
                "Parecer: Favoravel sem nao conformidades criticas.",
            ],
        )
        doc_bombeiros = _ensure_pdf_document(
            db,
            entity_id=entity.id,
            building_id=building.id,
            company_id=bombeiros.id,
            doc_type=DocumentType.FIREFIGHTER_REPORT,
            reference="BVB-2026-0312",
            title="Relatório de Intervenção — Bombeiros Voluntários de Bragança",
            file_name="relatorio-bombeiros-bvb-2026-0312.pdf",
            issued_at=date(2026, 9, 14),
            valid_until=None,
            issuer="Bombeiros Voluntários de Bragança",
            equipment_codes=["CEN-01", "EXT-08"],
            summary="Verificação de sobreaquecimento elétrico na copa; ambiente ventilado sem danos estruturais.",
            pdf_lines=[
                "RELATORIO DE INTERVENCAO - BOMBEIROS VOLUNTARIOS DE BRAGANCA",
                "Ocorrencia n.o BVB-2026-0312 | Data: 14/09/2026",
                "Acao: Verificacao termica na copa e confirmacao de extincao total.",
            ],
        )

        # 9. Registos de Segurança completos (RS 1 a RS 10)
        def ensure_record(record_number: str, **kwargs) -> SafetyRecord:
            rec = db.scalar(
                select(SafetyRecord).where(
                    SafetyRecord.building_id == building.id,
                    SafetyRecord.record_number == record_number,
                )
            )
            if rec:
                return rec
            rec = SafetyRecord(
                entity_id=entity.id,
                building_id=building.id,
                record_number=record_number,
                **kwargs,
            )
            db.add(rec)
            db.flush()
            return rec

        # RS 1 — Inspeção Regular
        rs1 = ensure_record(
            "RS1-2026-0001",
            rs_group=RSGroup.RS1,
            report_reference="ANEPC-INSP-2026-08",
            title="Inspeção regular periódica SCIE",
            description="Verificação integral das medidas de autoproteção, sinalização e caminhos de evacuação.",
            location_text="Todo o edifício",
            occurred_at=datetime(2026, 5, 18, 10, 0, tzinfo=timezone.utc),
            intervener_name="Eng. Rui Ferreira",
            intervener_role="Inspetor Credenciado ANEPC",
            cost=Decimal("280.00"),
            observations="Conformidade validada. Próxima inspeção regular em 2028.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
            details={"inspection_type": "INSPECAO", "other_attachments": "Planta de emergência"},
        )

        # RS 2 — Anomalia em instalação técnica
        ensure_record(
            "RS2-2026-0001",
            rs_group=RSGroup.RS2,
            floor_id=floors[1].id,
            installation_name="QGBT-P1",
            title="Disparo intermitente no relé diferencial do quadro geral",
            description="Detetado aquecimento ligeiro no disjuntor do circuito da copa durante inspeção mensal.",
            location_text="Piso 1 · Quadro elétrico (QGBT)",
            occurred_at=datetime(2026, 8, 4, 9, 15, tzinfo=timezone.utc),
            intervener_name=tech.name,
            intervener_role="Técnico de Manutenção Local",
            observations="Substituição programada no registo RS 4.",
            status=RecordStatus.CLOSED,
        )

        # RS 3 — Avarias abertas em equipamentos (EXT-03 e PCF-02)
        ext03 = equipments_by_code["EXT-03"]
        pcf02 = equipments_by_code["PCF-02"]
        rs3_ext03 = ensure_record(
            "RS3-2026-0001",
            rs_group=RSGroup.RS3,
            floor_id=floors[1].id,
            zone_id=zones["OPS1"].id,
            installation_name="EXT-03",
            title="Manómetro na zona vermelha — aguarda recarga",
            description="Pressão abaixo do limite operacional detetada em ronda semanal.",
            location_text="Piso 1 · Open space 1",
            occurred_at=now - timedelta(days=3),
            created_by_user_id=tech.id,
            reporter_name=tech.name,
            intervener_name=tech.name,
            intervener_role="Técnico Local",
            status=RecordStatus.OPEN,
        )
        if not db.scalar(select(Anomaly).where(Anomaly.safety_record_id == rs3_ext03.id)):
            db.add(
                Anomaly(
                    safety_record_id=rs3_ext03.id,
                    equipment_id=ext03.id,
                    severity=AnomalySeverity.HIGH,
                    detected_at=rs3_ext03.occurred_at,
                    assigned_to_user_id=tech.id,
                    requires_external_company=True,
                )
            )

        rs3_pcf02 = ensure_record(
            "RS3-2026-0002",
            rs_group=RSGroup.RS3,
            floor_id=floors[2].id,
            zone_id=zones["COR2"].id,
            installation_name="PCF-02",
            title="Mola hidráulica não fecha totalmente a folha da porta",
            description="A porta corta-fogo das escadas esquerdas fica entreaberta cerca de 5 cm.",
            location_text="Piso 2 · Escadas esquerdas",
            occurred_at=now - timedelta(days=1),
            created_by_user_id=manager.id,
            reporter_name=manager.name,
            intervener_name=manager.name,
            intervener_role="Gestor de Segurança",
            status=RecordStatus.OPEN,
        )
        if not db.scalar(select(Anomaly).where(Anomaly.safety_record_id == rs3_pcf02.id)):
            db.add(
                Anomaly(
                    safety_record_id=rs3_pcf02.id,
                    equipment_id=pcf02.id,
                    severity=AnomalySeverity.CRITICAL,
                    detected_at=rs3_pcf02.occurred_at,
                    assigned_to_user_id=tech.id,
                    requires_external_company=True,
                )
            )

        # RS 4 — Manutenção em instalação técnica
        ensure_record(
            "RS4-2026-0001",
            rs_group=RSGroup.RS4,
            floor_id=floors[1].id,
            installation_name="QGBT-P1",
            report_reference="EL-2026-088",
            title="Substituição de relé diferencial e revisão termográfica do QGBT",
            description="Aperto de bornes, ensaio de disparo e medição termográfica sem pontos quentes.",
            location_text="Piso 1 · Quadro elétrico (QGBT)",
            occurred_at=datetime(2026, 8, 12, 15, 0, tzinfo=timezone.utc),
            external_company_id=segurfogo.id,
            intervener_name="Eng. Paulo Costa",
            intervener_role="Técnico Responsável Eletrotecnia",
            cost=Decimal("195.00"),
            observations="Anomalia RS2-2026-0001 totalmente resolvida.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
        )

        # RS 5 — Manutenções periódicas validadas (Extintores e Carretéis)
        rs5_ext = ensure_record(
            "RS5-2026-0001",
            rs_group=RSGroup.RS5,
            floor_id=floors[1].id,
            installation_name="EXT-01..EXT-12",
            report_reference="LAUDO-EXT-2026-014",
            title="Manutenção preventiva anual da rede de extintores (NP 4413)",
            description="Verificação de pressão, estado das mangueiras, selagem e atualização de etiquetas.",
            location_text="Pisos 1 e 2",
            occurred_at=datetime(2026, 3, 12, 11, 0, tzinfo=timezone.utc),
            external_company_id=rui_ext.id,
            intervener_name="Rui Almeida",
            intervener_role="Técnico Certificado NP 4413",
            cost=Decimal("340.00"),
            observations="Laudo técnico e termo de responsabilidade arquivados.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
        )
        rs5_ria = ensure_record(
            "RS5-2026-0002",
            rs_group=RSGroup.RS5,
            floor_id=floors[1].id,
            installation_name="CAR-01..CAR-04",
            report_reference="LAUDO-RIA-2026-021",
            title="Ensaio de pressão e manutenção anual dos carretéis (RIA)",
            description="Ensaio de estanquidade e caudal nas 4 bocas de incêndio armadas.",
            location_text="Pisos 1 e 2",
            occurred_at=datetime(2026, 4, 20, 14, 30, tzinfo=timezone.utc),
            external_company_id=segurfogo.id,
            intervener_name="João Silva",
            intervener_role="Técnico SCIE",
            cost=Decimal("220.00"),
            observations="Todos os carretéis aprovados.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
        )

        # Vincula documentos aos registos e equipamentos sem duplicação
        for rec_obj, doc_obj, role in (
            (rs1, doc_inspecao, DocumentRole.PRIMARY_REPORT),
            (rs5_ext, doc_ext_laudo, DocumentRole.PRIMARY_REPORT),
            (rs5_ext, doc_ext_termo, DocumentRole.RESPONSIBILITY_TERM),
            (rs5_ria, doc_ria_laudo, DocumentRole.PRIMARY_REPORT),
        ):
            if not db.scalar(
                select(SafetyRecordDocument).where(
                    SafetyRecordDocument.safety_record_id == rec_obj.id,
                    SafetyRecordDocument.document_id == doc_obj.id,
                )
            ):
                db.add(SafetyRecordDocument(safety_record_id=rec_obj.id, document_id=doc_obj.id, role=role))

        for code in ("EXT-01", "EXT-02", "EXT-04", "EXT-05", "EXT-06", "EXT-07", "EXT-08", "EXT-09"):
            eq = equipments_by_code[code]
            if not db.scalar(
                select(MaintenanceIntervention).where(
                    MaintenanceIntervention.safety_record_id == rs5_ext.id,
                    MaintenanceIntervention.equipment_id == eq.id,
                )
            ):
                db.add(
                    MaintenanceIntervention(
                        safety_record_id=rs5_ext.id,
                        equipment_id=eq.id,
                        operation_id=operations[SystemType.EXTINGUISHER].id,
                        result=InterventionResult.APPROVED,
                        is_validated=True,
                        validated_at=rs5_ext.occurred_at,
                    )
                )
            for doc_obj in (doc_ext_laudo, doc_ext_termo):
                if not db.scalar(
                    select(EquipmentDocument).where(
                        EquipmentDocument.equipment_id == eq.id,
                        EquipmentDocument.document_id == doc_obj.id,
                    )
                ):
                    db.add(EquipmentDocument(equipment_id=eq.id, document_id=doc_obj.id))

        # RS 6 — Modificações / trabalhos perigosos
        ensure_record(
            "RS6-2026-0001",
            rs_group=RSGroup.RS6,
            floor_id=floors[1].id,
            zone_id=zones["SERV"].id,
            title="Instalação de bastidor adicional e selagem corta-fogo de passa-cabos",
            description="Trabalhos com perfuração e selagem intumescente na parede técnica dos servidores.",
            location_text="Piso 1 · Sala de servidores",
            occurred_at=datetime(2026, 7, 10, 9, 0, tzinfo=timezone.utc),
            started_at=datetime(2026, 7, 10, 9, 0, tzinfo=timezone.utc),
            ended_at=datetime(2026, 7, 10, 17, 30, tzinfo=timezone.utc),
            external_company_id=segurfogo.id,
            intervener_name="Eng. Tiago Lopes",
            intervener_role="Instalador Certificado",
            cost=Decimal("480.00"),
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
        )

        # RS 7 — Ocorrência SCIE concluída (com intervenção dos bombeiros concluída)
        rs7_done = ensure_record(
            "RS7-2026-0001",
            rs_group=RSGroup.RS7,
            floor_id=floors[1].id,
            zone_id=zones["COPA"].id,
            installation_name="EXT-08, CEN-01",
            title="Sobreaquecimento em equipamento elétrico na copa",
            description="Detetor de fumo da copa acionou a central CEN-01. Equipa interna desligou a energia e controlou o foco inicial com EXT-08.",
            location_text="Piso 1 · Copa / refeitório",
            occurred_at=datetime(2026, 9, 14, 13, 15, tzinfo=timezone.utc),
            intervener_name=manager.name,
            intervener_role="Gestor de Segurança",
            status=RecordStatus.CLOSED,
            details={
                "preventive_measures": "Substituição do eletrodoméstico avariado e verificação mensal das tomadas da copa.",
                "corrective_actions": "Corte imediato de energia, evacuação preventiva do piso e inspeção pelos Bombeiros Voluntários.",
                "firefighters_called": True,
                "equipments": [
                    {
                        "equipment_id": str(equipments_by_code["EXT-08"].id),
                        "asset_code": "EXT-08",
                        "equipment_type": "Extintor n.º 8",
                        "description": "Acionado brevemente para arrefecimento; posteriormente recarregado.",
                    },
                    {
                        "equipment_id": str(equipments_by_code["CEN-01"].id),
                        "asset_code": "CEN-01",
                        "equipment_type": "Central de deteção de incêndio",
                        "description": "Sinalizou corretamente o alarme da zona Copa.",
                    },
                ],
            },
        )

        # RS 8 (Concluído) — Relatório dos Bombeiros já anexado
        rs8_done = ensure_record(
            "RS8-2026-0001",
            rs_group=RSGroup.RS8,
            floor_id=floors[1].id,
            zone_id=zones["COPA"].id,
            report_reference="BVB-2026-0312",
            installation_name="COPA-P1",
            title="Intervenção dos Bombeiros Voluntários — verificação térmica na copa",
            description="Inspeção com câmara térmica e ventilação mecânica do espaço.",
            location_text="Piso 1 · Copa / refeitório",
            occurred_at=datetime(2026, 9, 14, 13, 25, tzinfo=timezone.utc),
            started_at=datetime(2026, 9, 14, 13, 25, tzinfo=timezone.utc),
            ended_at=datetime(2026, 9, 14, 14, 10, tzinfo=timezone.utc),
            external_company_id=bombeiros.id,
            intervener_name="Chefe Nuno Barros",
            intervener_role="Bombeiros Voluntários de Bragança",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
            details={
                "origin_occurrence_id": str(rs7_done.id),
                "origin_occurrence_number": rs7_done.record_number,
                "pending_firefighter_report": False,
                "firefighter_report_document_id": str(doc_bombeiros.id),
            },
        )
        if not db.scalar(
            select(SafetyRecordDocument).where(
                SafetyRecordDocument.safety_record_id == rs8_done.id,
                SafetyRecordDocument.document_id == doc_bombeiros.id,
            )
        ):
            db.add(
                SafetyRecordDocument(
                    safety_record_id=rs8_done.id,
                    document_id=doc_bombeiros.id,
                    role=DocumentRole.PRIMARY_REPORT,
                )
            )
        if not db.scalar(
            select(SafetyRecordLink).where(
                SafetyRecordLink.source_record_id == rs8_done.id,
                SafetyRecordLink.target_record_id == rs7_done.id,
            )
        ):
            db.add(
                SafetyRecordLink(
                    source_record_id=rs8_done.id,
                    target_record_id=rs7_done.id,
                    relation_type=RecordLinkType.ORIGINATED_FROM,
                    notes="Intervenção dos bombeiros na ocorrência da copa",
                )
            )

        # RS 7 + RS 8 PENDENTE (para o júri ver a tarefa pendente de laudo dos bombeiros na Visão Geral!)
        rs7_pending_ff = ensure_record(
            "RS7-2026-0002",
            rs_group=RSGroup.RS7,
            floor_id=floors[1].id,
            zone_id=zones["SERV"].id,
            installation_name="CEN-01, PCF-06",
            title="Alarme de fumo na antecâmara da sala de servidores",
            description="Acionamento preventivo dos bombeiros após cheiro a queimado numa UPS.",
            location_text="Piso 1 · Sala de servidores",
            occurred_at=now - timedelta(days=2),
            intervener_name=manager.name,
            intervener_role="Gestor de Segurança",
            status=RecordStatus.OPEN,
            details={
                "firefighters_called": True,
                "preventive_measures": "Desligamento e revisão completa do banco de baterias da UPS.",
                "corrective_actions": "Isolamento da sala pela porta corta-fogo PCF-06 e acompanhamento pelos bombeiros.",
                "equipments": [
                    {
                        "equipment_id": str(equipments_by_code["PCF-06"].id),
                        "asset_code": "PCF-06",
                        "equipment_type": "Porta corta-fogo",
                        "description": "Isolou a sala de servidores durante a verificação.",
                    }
                ],
            },
        )
        rs8_pending = ensure_record(
            "RS8-2026-0002",
            rs_group=RSGroup.RS8,
            floor_id=floors[1].id,
            zone_id=zones["SERV"].id,
            installation_name="CEN-01, PCF-06",
            title="Laudo dos bombeiros — Alarme na sala de servidores",
            description="Aguarda o anexo do relatório oficial de intervenção dos Bombeiros Voluntários.",
            location_text="Piso 1 · Sala de servidores",
            occurred_at=now - timedelta(days=2),
            started_at=now - timedelta(days=2),
            intervener_name=manager.name,
            intervener_role="Bombeiros / Emergência",
            status=RecordStatus.OPEN,
            details={
                "origin_occurrence_id": str(rs7_pending_ff.id),
                "origin_occurrence_number": rs7_pending_ff.record_number,
                "pending_firefighter_report": True,
            },
        )
        if not db.scalar(
            select(SafetyRecordLink).where(
                SafetyRecordLink.source_record_id == rs8_pending.id,
                SafetyRecordLink.target_record_id == rs7_pending_ff.id,
            )
        ):
            db.add(
                SafetyRecordLink(
                    source_record_id=rs8_pending.id,
                    target_record_id=rs7_pending_ff.id,
                    relation_type=RecordLinkType.ORIGINATED_FROM,
                    notes="Aguarda laudo de intervenção dos bombeiros",
                )
            )

        # RS 9 — Ação de formação
        ensure_record(
            "RS9-2026-0001",
            rs_group=RSGroup.RS9,
            report_reference="FORM-SCIE-2026-02",
            title="Formação prática em 1.ª intervenção e manuseamento de extintores",
            location_text="Piso 2 · Sala de formação",
            occurred_at=datetime(2026, 6, 22, 14, 0, tzinfo=timezone.utc),
            external_company_id=segurfogo.id,
            intervener_name="Formador Luís Castro",
            intervener_role="Formador Certificado CCP / SCIE",
            cost=Decimal("450.00"),
            observations="Lista de presenças e certificados arquivados.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
            details={"training_type": "1.ª Intervenção SCIE", "trainees_count": 18},
        )

        # RS 10 — Simulacro de evacuação
        ensure_record(
            "RS10-2026-0001",
            rs_group=RSGroup.RS10,
            report_reference="SIM-2026-01",
            title="Simulacro geral de evacuação com cenário de foco no Piso 1",
            location_text="Todo o edifício · Ponto de encontro exterior",
            occurred_at=datetime(2026, 10, 15, 10, 30, tzinfo=timezone.utc),
            intervener_name=manager.name,
            intervener_role="Delegada de Segurança",
            observations="Evacuação completa em 2 min 48 seg sem incidentes.",
            signature_rubric="M. Silva",
            status=RecordStatus.VALIDATED,
            details={
                "modality": "Evacuação geral",
                "participating_entities": ["Equipa Interna SCIE", "Bombeiros Voluntários de Bragança"],
                "participants_count": 64,
            },
        )

        # 10. Alertas ativos no sino do cabeçalho
        alert_specs = [
            (
                ext03.id,
                AlertType.CRITICAL_ANOMALY,
                "[EXT-03] Manómetro na zona vermelha — agendar recarga urgente.",
                now - timedelta(hours=2),
            ),
            (
                pcf02.id,
                AlertType.CRITICAL_ANOMALY,
                "[PCF-02] Porta corta-fogo das escadas esquerdas não fecha totalmente.",
                now - timedelta(hours=5),
            ),
            (
                equipments_by_code["CEN-01"].id,
                AlertType.MAINTENANCE_DUE_60D,
                "[CEN-01] Inspeção da central de deteção vence em menos de 60 dias.",
                now - timedelta(days=1),
            ),
            (
                None,
                AlertType.MISSING_INFO,
                "Anexar relatório de intervenção dos bombeiros — Alarme na sala de servidores.",
                now - timedelta(days=2),
            ),
        ]
        for eq_id, alert_type, message, triggered_at in alert_specs:
            exists = db.scalar(
                select(Alert).where(
                    Alert.building_id == building.id,
                    Alert.message == message,
                )
            )
            if not exists:
                db.add(
                    Alert(
                        entity_id=entity.id,
                        building_id=building.id,
                        equipment_id=eq_id,
                        alert_type=alert_type,
                        status=AlertStatus.ACTIVE,
                        message=message,
                        triggered_at=triggered_at,
                    )
                )

        db.commit()

        print("\n============================================================")
        print("  SOTER — Banco populado com cenário completo para o júri!")
        print("============================================================")
        print(f"Edifício:          {building.name} ({len(EQUIPMENT_ROWS)} equipamentos)")
        print("Páginas principais:")
        print("  • Visão geral:        http://127.0.0.1:8000/")
        print("  • Plantas 2D/3D:      http://127.0.0.1:8000/plantas")
        print("  • Histórico:          http://127.0.0.1:8000/historico")
        print("  • Documentos (PDF):   http://127.0.0.1:8000/documentos")
        print("  • Equipamentos:       http://127.0.0.1:8000/equipamentos")
        print("Exemplos de página pública por QR Code:")
        print(f"  • Em dia (EXT-01):    http://127.0.0.1:8000/p/equipment/{equipments_by_code['EXT-01'].qr_code}")
        print(f"  • Avaria (EXT-03):    http://127.0.0.1:8000/p/equipment/{equipments_by_code['EXT-03'].qr_code}")
        print("============================================================\n")
    finally:
        db.close()


if __name__ == "__main__":
    seed_jury_demo()
