"""Extrator determinístico local (PyMuPDF) para Relatórios de Manutenção SCIE — Norma NP 4413.

Substitui a dependência externa do Gemini por parsing direto de tabelas e campos
estruturados do PDF em memória, sem chamadas de rede nem chaves de API.
"""

from datetime import datetime
import re
from typing import Any

from app.core.exceptions import AppException
from app.modules.documents.extraction_schemas import ExtractedReport, ExtinguisherItem


def _clean(value: str | None) -> str:
    """Normaliza quebras de linha, hífens partidos e espaços repetidos numa célula de PDF."""
    if not value:
        return ""
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffd", "-")
    # Junta palavras/códigos partidos no hífen por quebra de linha (ex.: "SN-\n10482" -> "SN-10482")
    text = re.sub(r"-\s*\n\s*", "-", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _extract_after_label(text: str, label_pattern: str) -> str:
    """Extrai o valor após um rótulo 'Rótulo: valor' dentro de uma célula ou bloco."""
    match = re.search(rf"{label_pattern}\s*:\s*(.+)", text, flags=re.IGNORECASE)
    if not match:
        return ""
    return _clean(match.group(1))


def _extract_multiline_field(block: str, label_pattern: str, stop_patterns: list[str]) -> str:
    """Extrai campo dentro de um bloco com várias linhas (ex.: cabeçalho ou página 2)."""
    stop_regex = "|".join(stop_patterns)
    pattern = rf"{label_pattern}\s*:\s*(.*?)(?=\n\s*(?:{stop_regex})\s*:|\Z)"
    match = re.search(pattern, block, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    return _clean(match.group(1))


def _parse_numbered_list(value: str) -> list[str]:
    """Divide listas numeradas do tipo '1) item A | 2) item B' em entradas ordenadas."""
    if not value:
        return []
    parts = re.split(r"(?:\s*\|\s*|\s+)(?=\d+\)\s)", value.strip())
    items: list[str] = []
    for part in parts:
        cleaned = re.sub(r"^\d+\)\s*", "", part).strip(" |")
        if cleaned:
            items.append(cleaned)
    return items


def _to_iso_date(raw: str) -> str:
    cleaned = _clean(raw)
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _parse_extinguisher_table(rows: list[list[str | None]]) -> list[ExtinguisherItem]:
    """Converte as linhas não vazias da tabela de extintores (Secção 3) em ExtinguisherItem."""
    items: list[ExtinguisherItem] = []
    if not rows:
        return items

    header_idx = -1
    for idx, row in enumerate(rows):
        joined = " ".join(_clean(cell) for cell in row if cell).lower()
        if "id int" in joined and ("série" in joined or "serie" in joined):
            header_idx = idx
            break

    data_rows = rows[header_idx + 1 :] if header_idx >= 0 else rows
    for row in data_rows:
        cells = [_clean(cell) for cell in row]
        # Ignora linhas totalmente vazias ou de legenda
        if not any(cells):
            continue
        id_int = cells[0] if len(cells) > 0 else ""
        if not id_int or id_int.lower().startswith("códigos de operação"):
            continue
        items.append(
            ExtinguisherItem(
                id_int=id_int,
                serial_number=cells[1] if len(cells) > 1 else "",
                brand_model=cells[2] if len(cells) > 2 else "",
                extinguishing_agent=cells[3] if len(cells) > 3 else "",
                capacity=cells[4] if len(cells) > 4 else "",
                manufacture_year=cells[5] if len(cells) > 5 else "",
                building_location=cells[6] if len(cells) > 6 else "",
                operation_performed=cells[7] if len(cells) > 7 else "",
                next_maintenance=cells[8] if len(cells) > 8 else "",
                status_notes=cells[9] if len(cells) > 9 else "",
            )
        )
    return items


def _collect_all_cells(doc: Any) -> tuple[list[str], list[list[list[str | None]]]]:
    """Extrai todas as tabelas e células individuais de todas as páginas via PyMuPDF."""
    all_cells: list[str] = []
    all_tables: list[list[list[str | None]]] = []
    for page in doc:
        found = page.find_tables()
        for table in found.tables:
            rows = table.extract()
            if not rows:
                continue
            all_tables.append(rows)
            for row in rows:
                for cell in row:
                    if cell and cell.strip():
                        all_cells.append(cell)
    return all_cells, all_tables


def extract_report(content: bytes, mime_type: str) -> ExtractedReport:
    """Extrai metadados e linhas de equipamentos de um PDF de relatório NP 4413 em memória."""
    if mime_type != "application/pdf":
        raise AppException(
            "Extração automática disponível para relatórios em PDF. Para imagens, preencha os campos manualmente.",
            422,
        )

    try:
        import pymupdf
    except ModuleNotFoundError as exc:
        raise AppException(
            "Extração automática de PDF indisponível neste ambiente.",
            status_code=503,
        ) from exc

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise AppException(
            "Não foi possível abrir o ficheiro PDF. Verifique se o documento não está corrompido.",
            422,
        ) from exc

    try:
        full_text = "\n".join(page.get_text("text") for page in doc)
        all_cells, all_tables = _collect_all_cells(doc)
    finally:
        doc.close()

    if not full_text.strip() and not all_cells:
        raise AppException(
            "O PDF não contém texto selecionável (pode ser uma digitalização). Preencha os campos manualmente.",
            422,
        )

    data: dict[str, str] = {}
    extinguishers: list[ExtinguisherItem] = []

    # 1. Tabela de extintores (Secção 3 — 8+ colunas com "ID Int." e "N.º de Série")
    for rows in all_tables:
        if any(
            cell and "id int" in _clean(cell).lower()
            for row in rows[:2]
            for cell in row
        ):
            extinguishers.extend(_parse_extinguisher_table(rows))

    # 2. Campos chave-valor nas células das tabelas (Cabeçalho + Secções 1, 2, 4 e 5)
    cell_label_map = [
        ("executor_company", r"Empresa\s*/\s*Denomina[çc][ãa]o\s+Social"),
        ("executor_nif", r"NIPC\s*/\s*NIF"),
        ("executor_address", r"Sede\s*/\s*Morada"),
        ("anepc_registration", r"Registo\s+ANEPC\s*N\.?[º°o]?"),
        ("executor_contact", r"Telefone\s*/\s*E-?mail"),
        ("np4413_certificate", r"Certificado\s+NP\s*4413\s*N\.?[º°o]?"),
        ("client_name", r"Entidade\s*/\s*Cliente"),
        ("client_nif", r"NIF\s+Cliente"),
        ("installation_address", r"Local\s+da\s+Instala[çc][ãa]o"),
        ("utilization_type_risk_cat", r"Utiliza[çc][ãa]o-?Tipo\s*/\s*Cat\.\s*Risco"),
        ("safety_officer", r"Respons[áa]vel\s+de\s+Seguran[çc]a(?:\s*\(RS\))?"),
        ("purchase_order_contact", r"Contato\s*/\s*Ordem\s+de\s+Compra|Contacto\s*/\s*Ordem\s+de\s+Compra"),
        ("replaced_raw", r"Equipamento\s+Retirado\s*\([^)]*\)"),
        ("replacement_reason_raw", r"Motivo\s+do\s+Abate\s*/\s*Troca"),
        ("new_installed_raw", r"Equipamento\s+Novo\s+Instalado\s*\([^)]*\)"),
        ("transport_guide_ce", r"Guia\s+de\s+Transporte\s*/\s*Certificado\s+CE\s*N\.?[º°o]?"),
        ("technical_notes", r"Observa[çc][õo]es\s+T[ée]cnicas\s+e\s+Recomenda[çc][õo]es"),
        ("compliant_units_total", r"Total\s+de\s+Extintores\s+Conformes"),
    ]

    for raw_cell in all_cells:
        cleaned_cell = _clean(raw_cell)
        # Cabeçalho direito pode conter vários campos na mesma célula
        if "relatório n" in cleaned_cell.lower() or "relatorio n" in cleaned_cell.lower():
            val = _extract_multiline_field(
                raw_cell,
                r"Relat[óo]rio\s*N\.?[º°o]?",
                [r"Data\s+da\s+Interven[çc][ãa]o", r"Tipo\s+de\s+Servi[çc]o", r"Folha"],
            )
            if val:
                data["report_number"] = val
            val_date = _extract_multiline_field(
                raw_cell,
                r"Data\s+da\s+Interven[çc][ãa]o",
                [r"Tipo\s+de\s+Servi[çc]o", r"Folha"],
            )
            if val_date:
                data["intervention_date"] = val_date
            val_svc = _extract_multiline_field(
                raw_cell,
                r"Tipo\s+de\s+Servi[çc]o",
                [r"Folha"],
            )
            if val_svc:
                data["service_type"] = val_svc

        # Página 2: blocos de assinatura (Entidade Executante vs Cliente)
        if "pela entidade executante" in cleaned_cell.lower():
            data["technician_name"] = _extract_multiline_field(
                raw_cell,
                r"Nome\s+do\s+T[ée]cnico",
                [r"C[ée]dula[^:\n]*", r"Assinatura[^:\n]*", r"Data"],
            )
            data["technician_certificate"] = _extract_multiline_field(
                raw_cell,
                r"C[ée]dula\s*/\s*Certificado\s+T[ée]cnico\s*N\.?[º°o]?",
                [r"Assinatura[^:\n]*", r"Data"],
            )
            data["technician_sign_date"] = _extract_multiline_field(
                raw_cell, r"Data", [r"PELO\s+CLIENTE"]
            )
        elif "pelo cliente" in cleaned_cell.lower():
            data["client_sign_date"] = _extract_multiline_field(raw_cell, r"Data", [r"FIM"])

        for field_key, label_regex in cell_label_map:
            if field_key in data and data[field_key]:
                continue
            val = _extract_after_label(cleaned_cell, label_regex)
            if val:
                data[field_key] = val

    # 3. Fallback por texto corrido para campos de cabeçalho/entidade caso o PDF não tenha bordas de tabela
    text_fallbacks = [
        ("report_number", r"Relat[óo]rio\s*N\.?[º°o]?\s*:\s*([^\n]+)"),
        ("intervention_date", r"Data\s+da\s+Interven[çc][ãa]o\s*:\s*([0-9]{2}[/-][0-9]{2}[/-][0-9]{4})"),
        ("service_type", r"Tipo\s+de\s+Servi[çc]o\s*:\s*([^\n]+)"),
        ("executor_company", r"Empresa\s*/\s*Denomina[çc][ãa]o\s+Social\s*:\s*([^\n]+?)(?:\s+NIPC|\n)"),
        ("anepc_registration", r"Registo\s+ANEPC\s*N\.?[º°o]?\s*:\s*([^\n]+)"),
        ("technician_name", r"Nome\s+do\s+T[ée]cnico\s*:\s*([^\n]+)"),
    ]
    for field_key, regex in text_fallbacks:
        if not data.get(field_key):
            m = re.search(regex, full_text, flags=re.IGNORECASE)
            if m:
                data[field_key] = _clean(m.group(1))

    # 4. Vincula equipamentos retirados e motivos de abate (Secção 4) a cada linha de extintor
    replaced_items = _parse_numbered_list(data.get("replaced_raw", ""))
    reason_items = _parse_numbered_list(data.get("replacement_reason_raw", ""))
    for idx, ext in enumerate(extinguishers):
        if idx < len(replaced_items) and not ext.replaced_equipment:
            ext.replaced_equipment = replaced_items[idx]
        if idx < len(reason_items) and not ext.replacement_reason:
            ext.replacement_reason = reason_items[idx]

    # 5. Classificação do tipo de documento e título legível
    lower_text = full_text.lower()
    if "termo de responsabilidade" in lower_text or "declaração de responsabilidade" in lower_text:
        doc_type = "RESPONSIBILITY_TERM"
        default_title = "Declaração / Termo de Responsabilidade"
    elif "relatório de manutenção" in lower_text or "ficha de intervenção técnica" in lower_text:
        doc_type = "TECHNICAL_REPORT"
        default_title = (
            f"Relatório de Manutenção {data['report_number']}"
            if data.get("report_number")
            else "Relatório de Manutenção Técnica (NP 4413)"
        )
    elif "inspeção" in lower_text or "vistoria" in lower_text:
        doc_type = "INSPECTION_REPORT"
        default_title = "Relatório de Inspeção SCIE"
    else:
        doc_type = "TECHNICAL_REPORT"
        default_title = "Relatório Técnico de Manutenção"

    standard_legislation = "Norma NP 4413 (DL 220/2008 · Portaria 1532/2008)" if "4413" in full_text else ""

    summary_parts: list[str] = []
    if data.get("service_type"):
        summary_parts.append(f"Tipo de serviço: {data['service_type']}.")
    if data.get("new_installed_raw"):
        summary_parts.append(f"Equipamento novo instalado: {data['new_installed_raw']}.")
    if data.get("transport_guide_ce"):
        summary_parts.append(f"Guia / Cert. CE: {data['transport_guide_ce']}.")

    issued_iso = _to_iso_date(data.get("intervention_date", "")) or _to_iso_date(
        data.get("technician_sign_date", "")
    )

    return ExtractedReport(
        title=default_title,
        document_type=doc_type,
        issued_at=issued_iso,
        summary=" ".join(summary_parts),
        report_number=data.get("report_number", ""),
        intervention_date=data.get("intervention_date", ""),
        service_type=data.get("service_type", ""),
        standard_legislation=standard_legislation,
        executor_company=data.get("executor_company", ""),
        executor_nif=data.get("executor_nif", ""),
        executor_address=data.get("executor_address", ""),
        anepc_registration=data.get("anepc_registration", ""),
        executor_contact=data.get("executor_contact", ""),
        np4413_certificate=data.get("np4413_certificate", ""),
        client_name=data.get("client_name", ""),
        client_nif=data.get("client_nif", ""),
        installation_address=data.get("installation_address", ""),
        utilization_type_risk_cat=data.get("utilization_type_risk_cat", ""),
        safety_officer=data.get("safety_officer", ""),
        purchase_order_contact=data.get("purchase_order_contact", ""),
        technician_name=data.get("technician_name", ""),
        technician_certificate=data.get("technician_certificate", ""),
        technician_sign_date=data.get("technician_sign_date", ""),
        client_sign_date=data.get("client_sign_date", ""),
        transport_guide_ce=data.get("transport_guide_ce", ""),
        compliant_units_total=data.get("compliant_units_total", ""),
        technical_notes=data.get("technical_notes", ""),
        extinguishers=extinguishers,
    )
