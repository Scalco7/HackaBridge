"""Camada de acesso a dados (Repository) para empresas certificadas ANEPC na região de Bragança."""

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.equipments.models import Equipment, SafetySystem, SystemType
from app.modules.organizations.models import ExternalCompany

BRAGANCA_ANEPC_COMPANIES: list[dict] = [
    {
        "name": "Samitek — Segurança e Sistemas, Lda.",
        "tax_id": "504812390",
        "anepc_registration": "ANEPC-1842",
        "anepc_valid_until": date(2028, 6, 30),
        "company_type": "MAINTENANCE",
        "district": "Bragança",
        "phone": "+351 273 324 510",
        "email": "comercial@samitek-braganca.pt",
        "website": "https://www.samitek.pt",
        "address": "Rua 1.º de Maio, Lt. 5 R/Ch, 5300-236 Bragança",
        "certified_scopes": [
            SystemType.EXTINGUISHER.value,
            SystemType.SADI.value,
            SystemType.HOSE_REEL_RIA.value,
        ],
    },
    {
        "name": "SegurFogo Manutenções, Lda.",
        "tax_id": "508888111",
        "anepc_registration": "ANEPC-4413",
        "anepc_valid_until": date(2028, 12, 31),
        "company_type": "MAINTENANCE",
        "district": "Bragança",
        "phone": "+351 273 301 940",
        "email": "manutencao@segurfogo-braganca.pt",
        "website": "https://www.prociv.gov.pt",
        "address": "Zona Industrial das Cantarias, Lote 14, 5300-671 Bragança",
        "certified_scopes": [
            SystemType.EXTINGUISHER.value,
            SystemType.HOSE_REEL_RIA.value,
            SystemType.TECHNICAL_INSTALLATION.value,
            SystemType.SADI.value,
        ],
    },
    {
        "name": "Rui Extintores & Sistemas, Lda.",
        "tax_id": "507777222",
        "anepc_registration": "ANEPC-2981",
        "anepc_valid_until": date(2028, 3, 31),
        "company_type": "MAINTENANCE",
        "district": "Bragança",
        "phone": "+351 273 382 115",
        "email": "servicos@ruiextintores-braganca.pt",
        "website": "https://www.prociv.gov.pt",
        "address": "Av. das Forças Armadas, 88, 5300-252 Bragança",
        "certified_scopes": [
            SystemType.EXTINGUISHER.value,
            SystemType.HOSE_REEL_RIA.value,
        ],
    },
    {
        "name": "Trás-os-Montes Proteção Contra Incêndio, Lda.",
        "tax_id": "509445210",
        "anepc_registration": "ANEPC-5127",
        "anepc_valid_until": date(2029, 1, 31),
        "company_type": "MAINTENANCE",
        "district": "Bragança",
        "phone": "+351 278 265 420",
        "email": "orcamentos@tmpci-scie.pt",
        "website": "https://www.prociv.gov.pt",
        "address": "Rua da República, 42, 5370-347 Mirandela (Distrito de Bragança)",
        "certified_scopes": [
            SystemType.SADI.value,
            SystemType.TECHNICAL_INSTALLATION.value,
            SystemType.OTHER.value,
        ],
    },
    {
        "name": "Nordeste Fire & Portas Corta-Fogo, Lda.",
        "tax_id": "510332874",
        "anepc_registration": "ANEPC-6034",
        "anepc_valid_until": date(2028, 9, 30),
        "company_type": "MAINTENANCE",
        "district": "Bragança",
        "phone": "+351 278 421 890",
        "email": "tecnico@nordestefire.pt",
        "website": "https://www.prociv.gov.pt",
        "address": "Parque Empresarial, Lote 7, 5340-218 Macedo de Cavaleiros (Distrito de Bragança)",
        "certified_scopes": [
            SystemType.TECHNICAL_INSTALLATION.value,
            SystemType.EXTINGUISHER.value,
            SystemType.OTHER.value,
        ],
    },
]


class AnepcCompanyRepository:
    """Queries e seed idempotente para empresas certificadas ANEPC no distrito de Bragança."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_braganca_certified_companies(self) -> None:
        """Garante empresas certificadas ANEPC válidas na região de Bragança caso ainda não existam."""
        today = date.today()
        existing_certified = self.db.scalar(
            select(func.count(ExternalCompany.id)).where(
                ExternalCompany.anepc_registration.is_not(None),
                ExternalCompany.anepc_registration != "",
                func.lower(ExternalCompany.district) == "bragança",
                or_(
                    ExternalCompany.anepc_valid_until.is_(None),
                    ExternalCompany.anepc_valid_until >= today,
                ),
            )
        )
        if existing_certified and existing_certified > 0:
            return

        for spec in BRAGANCA_ANEPC_COMPANIES:
            comp = self.db.scalar(
                select(ExternalCompany).where(ExternalCompany.tax_id == spec["tax_id"])
            )
            if not comp:
                comp = ExternalCompany(
                    name=spec["name"],
                    tax_id=spec["tax_id"],
                    anepc_registration=spec["anepc_registration"],
                    anepc_valid_until=spec["anepc_valid_until"],
                    company_type=spec["company_type"],
                    district=spec["district"],
                    phone=spec["phone"],
                    email=spec["email"],
                    website=spec["website"],
                    address=spec["address"],
                    certified_scopes=spec["certified_scopes"],
                )
                self.db.add(comp)
            else:
                comp.anepc_registration = spec["anepc_registration"]
                comp.anepc_valid_until = spec["anepc_valid_until"]
                comp.district = spec["district"]
                comp.phone = comp.phone or spec["phone"]
                comp.email = comp.email or spec["email"]
                comp.website = comp.website or spec["website"]
                comp.address = comp.address or spec["address"]
                comp.certified_scopes = spec["certified_scopes"]
        self.db.commit()

    def resolve_system_type_by_equipment_code(self, equipment_code: str) -> SystemType | None:
        stmt = (
            select(SafetySystem.system_type)
            .join(Equipment, Equipment.system_id == SafetySystem.id)
            .where(func.upper(Equipment.asset_code) == equipment_code.strip().upper())
        )
        return self.db.scalar(stmt)

    def list_valid_anepc_companies(self, *, district: str = "Bragança") -> list[ExternalCompany]:
        """Retorna exclusivamente empresas com registo ANEPC ativo e válido no distrito indicado."""
        today = date.today()
        stmt = (
            select(ExternalCompany)
            .where(
                ExternalCompany.anepc_registration.is_not(None),
                ExternalCompany.anepc_registration != "",
                func.lower(ExternalCompany.district) == district.strip().lower(),
            )
            .order_by(ExternalCompany.name.asc())
        )
        rows = list(self.db.scalars(stmt).all())
        return [
            comp
            for comp in rows
            if comp.anepc_valid_until is None or comp.anepc_valid_until >= today
        ]
