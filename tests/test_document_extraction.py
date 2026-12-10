"""Pré-preenchimento sem persistência nem chamadas reais ao fornecedor."""

from io import BytesIO

import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException
from app.integrations.gemini_extractor import extract_report
from app.modules.documents import extraction_service
from app.modules.documents.extraction_schemas import ExtinguisherItem, ExtractedReport
from app.modules.documents.router import extract_document


def test_extract_maps_report_to_editable_fields_and_closes_file(monkeypatch, tmp_path):
    report = ExtractedReport(
        title="Laudo de manutenção",
        document_type="TECHNICAL_REPORT",
        issued_at="02/01/2026",
        report_number="2026/0842",
        executor_company="Empresa SCIE",
        extinguishers=[
            ExtinguisherItem(
                id_int="EXT-001",
                serial_number="SN-NOVO",
                replaced_equipment="SN-ANTIGO",
                replacement_reason="Fuga de pó",
                operation_performed="Substituição",
                next_maintenance="01/2027",
            )
        ],
    )
    seen = []

    def fake_extract(content, mime_type):
        seen.append((content, mime_type))
        return report

    monkeypatch.setattr(extraction_service, "extract_report", fake_extract)
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    file = UploadFile(filename="laudo.pdf", file=BytesIO(b"%PDF-1.4 example"))
    result = extract_document(file)
    assert file.file.closed
    assert seen == [(b"%PDF-1.4 example", "application/pdf")]
    assert result["issued_at"] == "2026-01-02"
    assert result["reference"] == "2026/0842"
    assert result["equipment_codes"] == "EXT-001"
    assert result["issuer"] == "Empresa SCIE"
    assert "SN-ANTIGO" in result["summary"] and "Fuga de pó" in result["summary"]
    assert not list(tmp_path.iterdir())


def test_absent_data_is_not_invented():
    result = extraction_service.form_suggestions(ExtractedReport(intervention_date="01/01/2026"))
    assert result["issued_at"] == ""
    assert result["issuer"] == ""
    assert result["equipment_codes"] == ""
    assert result["summary"] == ""


@pytest.mark.parametrize("content", [b"", b"not a PDF", b"%PDF-" + b"x" * (15 * 1024 * 1024)])
def test_invalid_files_never_reach_provider(content, monkeypatch):
    def unexpected_call(*args):
        pytest.fail("O fornecedor não deve receber ficheiros inválidos")

    monkeypatch.setattr(extraction_service, "extract_report", unexpected_call)
    file = UploadFile(filename="fake.pdf", file=BytesIO(content))
    with pytest.raises(AppException):
        extract_document(file)
    assert file.file.closed


def test_missing_key_returns_actionable_error(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    with pytest.raises(AppException, match="GEMINI_API_KEY") as error:
        extract_report(b"%PDF-", "application/pdf")
    assert error.value.status_code == 503
