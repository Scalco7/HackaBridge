"""Esquemas adaptados do extrator de relatórios de pdf_extractor/main.py."""

from typing import Literal

from pydantic import BaseModel, Field


class ExtinguisherItem(BaseModel):
    id_int: str = Field(default="", description="Internal ID, e.g. EXT-03")
    serial_number: str = Field(default="", description="New/current serial number, e.g. SN-9981204")
    brand_model: str = Field(default="", description="Brand and model, e.g. Kidde / K6ABC")
    extinguishing_agent: str = Field(
        default="", description="Agent type, e.g. Pó Químico ABC or CO2"
    )
    capacity: str = Field(default="", description="Capacity with unit, e.g. 6 kg")
    manufacture_year: str = Field(default="", description="Year of manufacture, e.g. 2026")
    building_location: str = Field(default="", description="Location inside building")
    operation_performed: str = Field(
        default="", description="Operation code/description, e.g. S (Novo)"
    )
    next_maintenance: str = Field(
        default="", description="Next maintenance date MM/YYYY, e.g. 12/2027"
    )
    replaced_equipment: str = Field(
        default="", description="Removed serial number and year if replaced"
    )
    replacement_reason: str = Field(
        default="", description="Reason for removal/replacement if applicable"
    )
    status_notes: str = Field(default="", description="Status or observations")


class MaintenanceReport(BaseModel):
    report_number: str = Field(default="", description="Relatório N.º, e.g. 2026/0842")
    intervention_date: str = Field(default="", description="Data da Intervenção, DD/MM/YYYY")
    service_type: str = Field(default="", description="Tipo de Serviço, e.g. Substituição")
    standard_legislation: str = Field(default="", description="Norma / Legislação applicable")

    # Executing Entity (Entidade Executante)
    executor_company: str = ""
    executor_nif: str = ""
    executor_address: str = ""
    anepc_registration: str = ""
    executor_contact: str = ""
    np4413_certificate: str = ""

    # Client & Site (Cliente e Local)
    client_name: str = ""
    client_nif: str = ""
    installation_address: str = ""
    utilization_type_risk_cat: str = ""
    safety_officer: str = Field(default="", description="Responsável de Segurança (RS)")
    purchase_order_contact: str = ""

    # Sign-off & Traceability
    technician_name: str = ""
    technician_certificate: str = ""
    technician_sign_date: str = ""
    client_sign_date: str = ""
    transport_guide_ce: str = Field(default="")
    compliant_units_total: str = Field(default="")
    technical_notes: str = Field(default="")

    # Equipment Rows
    extinguishers: list[ExtinguisherItem] = Field(default_factory=list)


class ExtractedReport(MaintenanceReport):
    """Dados ausentes ficam vazios, para confirmação no formulário."""

    title: str = ""
    document_type: Literal[
        "TECHNICAL_REPORT",
        "RESPONSIBILITY_TERM",
        "INSPECTION_REPORT",
        "PHOTO_EVIDENCE",
        "CERTIFICATE",
        "OTHER",
    ] = "OTHER"
    issued_at: str = Field(default="", description="Data de emissão explícita, YYYY-MM-DD.")
    summary: str = Field(
        default="", description="Resumo fiel em português, sem inferir conformidade."
    )
