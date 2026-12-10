"""Testes da extração determinística local de PDFs (Norma NP 4413) sem dependência do Gemini."""

from io import BytesIO

import fitz
import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException
from app.modules.documents import extraction_service
from app.modules.documents.extraction_schemas import ExtractedReport
from app.modules.documents.pdf_parser import extract_report
from app.modules.documents.router import extract_document


def _draw_table(page: fitz.Page, x0: float, y0: float, col_widths: list[float], rows: list[list[str]], row_h: float = 28) -> float:
    """Desenha uma tabela vetorial real com bordas e texto selecionável para testes do parser."""
    y = y0
    for row in rows:
        x = x0
        for idx, cell_text in enumerate(row):
            w = col_widths[idx]
            rect = fitz.Rect(x, y, x + w, y + row_h)
            page.draw_rect(rect, color=(0.5, 0.5, 0.5), width=0.5)
            page.insert_textbox(
                fitz.Rect(x + 2, y + 2, x + w - 2, y + row_h - 2),
                cell_text,
                fontsize=7.5,
                fontname="helv",
            )
            x += w
        y += row_h
    return y


def _build_np4413_sample_pdf() -> bytes:
    """Gera em memória um PDF de 2 páginas idêntico ao Relatório de Manutenção NP 4413."""
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)

    # Cabeçalho
    y = _draw_table(
        p1,
        35,
        30,
        [270, 255],
        [
            [
                "RELATÓRIO DE MANUTENÇÃO E FICHA DE INTERVENÇÃO TÉCNICA\nEquipamentos SCIE — Norma NP 4413",
                "Relatório N.º: 2026/0842\nData da Intervenção: 08/12/2026\nTipo de Serviço: Substituição\nFolha: [1 / 1]",
            ]
        ],
        row_h=58,
    )

    # Secção 1: Entidade Executante
    y = _draw_table(
        p1,
        35,
        y + 16,
        [310, 215],
        [
            [
                "Empresa / Denominação Social: Nordeste Proteção & Incêndios, Lda.",
                "NIPC / NIF: 514 892 310",
            ],
            [
                "Sede / Morada: Zona Industrial das Cantarias, Lote 14, 5300-107 Bragança",
                "Registo ANEPC N.º: NEPC-1489-2026",
            ],
            [
                "Telefone / E-mail: +351 273 300 412 | assistencia@nordesteprotecao.pt",
                "Certificado NP 4413 N.º: CERT-NP4413-0912 (APCER)",
            ],
        ],
        row_h=28,
    )

    # Secção 2: Cliente e Local
    y = _draw_table(
        p1,
        35,
        y + 16,
        [310, 215],
        [
            [
                "Entidade / Cliente: Clínica Médica e Diagnóstico de Trás-os-Montes, S.A.",
                "NIF Cliente: 509 441 728",
            ],
            [
                "Local da Instalação: Avenida Sá Carneiro, N.º 48, 5300-252 Bragança",
                "Utilização-Tipo / Cat. Risco: UT V - Hospitalar / 2.ª Categoria",
            ],
            [
                "Responsável de Segurança (RS): Eng.º Rui Manuel Vasconcelos",
                "Contato / Ordem de Compra: OC-2026-119 / Tel.: 934 512 890",
            ],
        ],
        row_h=28,
    )

    # Secção 3: Tabela de Extintores (10 colunas)
    y = _draw_table(
        p1,
        35,
        y + 18,
        [38, 56, 52, 56, 30, 34, 78, 44, 48, 89],
        [
            [
                "ID Int.",
                "N.º de Série",
                "Marca / Modelo",
                "Agente Extintor",
                "Cap.",
                "Ano Fab.",
                "Localização no Edifício",
                "Op. Efetuada",
                "Próx. Manut.",
                "Estado / Obs.",
            ],
            [
                "EXT-03",
                "SN-9981204",
                "Kidde /\nK6ABC",
                "Pó Químico ABC",
                "6 kg",
                "2026",
                "Piso 0 - Corredor\nConsultórios",
                "S (Novo)",
                "12/2027",
                "Substitui SN-\n10482 (2006)",
            ],
            [
                "EXT-06",
                "SN-9981209",
                "Kidde /\nK2CO2",
                "CO2 (Dióx. Carb.)",
                "2 kg",
                "2026",
                "Piso 1 - Sala\nServidor / IT",
                "S (Novo)",
                "12/2027",
                "Substitui SN-\n22019 (2015)",
            ],
            ["", "", "", "", "", "", "", "", "", ""],
        ],
        row_h=34,
    )

    # Secção 4: Substituição / Abate
    _draw_table(
        p1,
        35,
        y + 18,
        [275, 250],
        [
            [
                "Equipamento Retirado (N.º Série / Ano): 1) SN-10482 (Fabrico 2006) | 2) SN-22019 (Fabrico 2015)",
                "Motivo do Abate / Troca: 1) Fim de vida útil (20 anos) | 2) Corrosão na válvula / Reprovado em inspeção",
            ],
            [
                "Equipamento Novo Instalado (N.º Série): 1) SN-9981204 (NP EN 3-7) | 2) SN-9981209 (NP EN 3-7)",
                "Guia de Transporte / Certificado CE N.º: GT-2026/0318 | Decl. Conf. CE-0048-2026",
            ],
            [
                "Observações Técnicas e Recomendações: Os dois extintores abatidos foram recolhidos para tratamento de resíduos (LER 16 05 04*).",
                "Total de Extintores Conformes: 02 unidades",
            ],
        ],
        row_h=44,
    )

    # Página 2: Secção 5 — Validação
    p2 = doc.new_page(width=595, height=842)
    _draw_table(
        p2,
        35,
        40,
        [262, 263],
        [
            [
                "PELA ENTIDADE EXECUTANTE (TÉCNICO NP 4413)\nNome do Técnico: Tiago Alexandre Morais\nCédula / Certificado Técnico N.º: TEC-NP4413-418\nAssinatura e Carimbo: SIGNED HERE\nData: 10/12/2026",
                "PELO CLIENTE / RESPONSÁVEL DE SEGURANÇA (RS)\nNome do Recetor / RS: Eng.º Rui Manuel Vasconcelos\nCargo / Função: Responsável de Segurança (SCIE)\nAssinatura e Carimbo: SIGNED HERE\nData: 10/12/2026",
            ]
        ],
        row_h=85,
    )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_local_np4413_pdf_parser_extracts_all_sections_accurately() -> None:
    pdf_bytes = _build_np4413_sample_pdf()
    report = extract_report(pdf_bytes, "application/pdf")

    assert report.document_type == "TECHNICAL_REPORT"
    assert report.report_number == "2026/0842"
    assert report.intervention_date == "08/12/2026"
    assert report.issued_at == "2026-12-08"
    assert report.service_type == "Substituição"
    assert report.executor_company == "Nordeste Proteção & Incêndios, Lda."
    assert report.executor_nif == "514 892 310"
    assert report.anepc_registration == "NEPC-1489-2026"
    assert report.technician_name == "Tiago Alexandre Morais"
    assert report.technician_certificate == "TEC-NP4413-418"
    assert "LER 16 05 04*" in report.technical_notes

    assert len(report.extinguishers) == 2
    ext03, ext06 = report.extinguishers
    assert ext03.id_int == "EXT-03"
    assert ext03.serial_number == "SN-9981204"
    assert ext03.brand_model == "Kidde / K6ABC"
    assert ext03.capacity == "6 kg"
    assert ext03.next_maintenance == "12/2027"
    assert ext03.status_notes == "Substitui SN-10482 (2006)"
    assert "SN-10482" in ext03.replaced_equipment
    assert "Fim de vida útil" in ext03.replacement_reason

    assert ext06.id_int == "EXT-06"
    assert ext06.serial_number == "SN-9981209"
    assert "SN-22019" in ext06.replaced_equipment
    assert "Corrosão na válvula" in ext06.replacement_reason


def test_extract_endpoint_prefills_form_without_persisting(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    pdf_bytes = _build_np4413_sample_pdf()
    file = UploadFile(filename="relatorio-np4413.pdf", file=BytesIO(pdf_bytes))

    result = extract_document(file)
    assert file.file.closed
    assert result["issued_at"] == "2026-12-08"
    assert result["reference"] == "2026/0842"
    assert result["issuer"] == "Nordeste Proteção & Incêndios, Lda."
    assert result["equipment_codes"] == "EXT-03, EXT-06"
    assert "EXT-03" in result["materials"] and "SN-9981204" in result["materials"]
    assert "LER 16 05 04*" in result["notes"]
    assert "Fim de vida útil" in result["summary"]
    assert not list(tmp_path.iterdir())


def test_absent_data_is_not_invented() -> None:
    result = extraction_service.form_suggestions(ExtractedReport())
    assert result["issued_at"] == ""
    assert result["issuer"] == ""
    assert result["equipment_codes"] == ""
    assert result["summary"] == ""


@pytest.mark.parametrize(
    "content",
    [b"", b"not a PDF", b"%PDF-" + b"x" * (15 * 1024 * 1024)],
    ids=["empty", "not_pdf", "too_large"],
)
def test_invalid_files_are_rejected(content: bytes) -> None:
    file = UploadFile(filename="fake.pdf", file=BytesIO(content))
    with pytest.raises(AppException):
        extract_document(file)
    assert file.file.closed


def test_non_pdf_image_returns_clear_message() -> None:
    with pytest.raises(AppException, match="PDF") as exc:
        extract_report(b"\x89PNG\r\n\x1a\n", "image/png")
    assert exc.value.status_code == 422
