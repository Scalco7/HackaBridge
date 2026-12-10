"""Conversão do relatório estruturado em sugestões editáveis do formulário."""

from datetime import datetime

from app.modules.documents.extraction_schemas import ExtractedReport
from app.modules.documents.pdf_parser import extract_report
from app.modules.documents.service import validate_file


def form_suggestions(report: ExtractedReport) -> dict[str, str]:
    issued_at = ""
    for raw_date in (report.issued_at, report.intervention_date, report.technician_sign_date):
        if not raw_date:
            continue
        for pattern in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                issued_at = datetime.strptime(raw_date.strip(), pattern).date().isoformat()
                break
            except ValueError:
                continue
        if issued_at:
            break

    summary = [
        value
        for value in (report.summary, report.service_type, report.technical_notes)
        if value.strip()
    ]
    materials_parts: list[str] = []
    for item in report.extinguishers:
        details = [item.id_int, item.building_location, item.operation_performed, item.status_notes]
        if item.serial_number:
            details.append(f"Série atual: {item.serial_number}")
        if item.replaced_equipment:
            details.append(f"Substituído: {item.replaced_equipment}")
        if item.replacement_reason:
            details.append(f"Motivo: {item.replacement_reason}")
        if item.next_maintenance:
            details.append(f"Próxima manutenção: {item.next_maintenance}")
        summary.append(" · ".join(value for value in details if value.strip()))

        if item.serial_number or item.brand_model:
            mat = " ".join(p for p in (item.id_int, item.brand_model, item.serial_number) if p)
            if mat:
                materials_parts.append(mat)

    return {
        "title": report.title[:200],
        "document_type": report.document_type,
        "issued_at": issued_at,
        "issuer": (report.executor_company or report.technician_name)[:150],
        "reference": report.report_number[:120],
        "equipment_codes": ", ".join(
            dict.fromkeys(
                item.id_int.strip() for item in report.extinguishers if item.id_int.strip()
            )
        )[:1000],
        "materials": "; ".join(dict.fromkeys(materials_parts))[:500],
        "notes": report.technical_notes[:2000],
        "summary": "\n".join(dict.fromkeys(value for value in summary if value))[:10000],
    }


def suggest_fields(content: bytes) -> dict[str, str]:
    _, mime_type = validate_file(content)
    return form_suggestions(extract_report(content, mime_type))
