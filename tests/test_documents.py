"""Persistência, retenção e integridade de originais documentais."""

import hashlib
import json
from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.modules.documents.schemas import DocumentCreate
from app.modules.documents.service import DocumentService, retention_date

METADATA = {
    "title": "Laudo EXT-001",
    "document_type": "TECHNICAL_REPORT",
    "issued_at": "2026-01-02",
    "issuer": "Empresa de manutenção",
    "reference": "LAUDO-42",
    "equipment_codes": "EXT-001, EXT-002, EXT-001",
    "summary": "Extintor substituído e funcionamento verificado.",
}
PDF = b"%PDF-1.4\n%%EOF"


def upload(client, content=PDF, metadata=None):
    return client.post(
        "/api/v1/documents",
        data={"metadata": json.dumps(metadata or METADATA)},
        files={"file": ("laudo.pdf", content, "application/pdf")},
    )


def test_upload_list_download_and_retention(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    response = upload(client)
    assert response.status_code == 201, response.text
    doc = response.json()
    assert doc["sha256_hash"] == hashlib.sha256(PDF).hexdigest()
    assert doc["equipment_codes"] == ["EXT-001", "EXT-002"]
    assert doc["summary"] == METADATA["summary"]
    assert date.fromisoformat(doc["retain_until"]).year == date.today().year + 10
    listed = client.get("/api/v1/documents").json()
    assert listed[0]["id"] == doc["id"]
    original = client.get(f"/api/v1/documents/{doc['id']}/download")
    assert original.content == PDF
    assert "attachment" in original.headers["content-disposition"]
    assert client.delete(f"/api/v1/documents/{doc['id']}/download").status_code == 405


def test_invalid_and_empty_upload_do_not_create_files(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    assert upload(client, b"<script>invalid</script>").status_code == 400
    assert upload(client, b"").status_code == 400
    assert upload(client, metadata={**METADATA, "title": "   "}).status_code == 422
    assert not list(tmp_path.iterdir())
    assert client.get("/api/v1/documents").json() == []


def test_same_name_keeps_both_originals_and_detects_corruption(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    first = upload(client).json()
    second = upload(client, PDF + b"second").json()
    assert first["id"] != second["id"]
    files = list((tmp_path / "documents").iterdir())
    assert len(files) == 2
    target = next(path for path in files if first["id"] in path.name)
    target.write_bytes(b"corrupted")
    assert client.get(f"/api/v1/documents/{first['id']}/download").status_code == 409
    assert client.get(f"/api/v1/documents/{second['id']}/download").content == PDF + b"second"


def test_retention_leap_day():
    assert retention_date(date(2024, 2, 29)) == date(2034, 2, 28)


def test_service_persists_across_sessions(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    service = DocumentService(db_session)
    first = service.create(DocumentCreate(**METADATA), "laudo.pdf", PDF)
    second = service.create(DocumentCreate(**METADATA), "laudo.pdf", PDF + b"second")
    with Session(db_session.get_bind()) as fresh_session:
        reopened = DocumentService(fresh_session)
        assert len(reopened.list_all()) == 2
        doc = reopened.download(first.id)
        assert doc.sha256_hash == hashlib.sha256(PDF).hexdigest()
        assert reopened.response(doc).summary == METADATA["summary"]
        assert first.id != second.id
        (tmp_path / doc.file_path).write_bytes(b"corrupt")
        with pytest.raises(AppException, match="integridade"):
            reopened.download(first.id)
        assert reopened.download(second.id).file_size_bytes == len(PDF + b"second")


def test_service_rejects_invalid_files(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    service = DocumentService(db_session)
    for content in [b"", b"<html>not a PDF</html>", b"%PDF-" + b"x" * (15 * 1024 * 1024)]:
        with pytest.raises(AppException):
            service.create(DocumentCreate(**METADATA), "report.pdf", content)
    assert not list(tmp_path.iterdir())
    assert service.list_all() == []


def test_download_supports_anomaly_photos_subfolder(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    anomalies_dir = tmp_path / "anomalies"
    anomalies_dir.mkdir(parents=True, exist_ok=True)
    img_bytes = b"\x89PNG\r\n\x1a\nfake-anomaly-photo"
    photo_path = anomalies_dir / "foto_teste.png"
    photo_path.write_bytes(img_bytes)

    from app.modules.documents.models import Document, DocumentType, ExtractionStatus
    from app.modules.organizations.models import Entity

    entity = Entity(name="Entidade Download", tax_id="509111222")
    db_session.add(entity)
    db_session.flush()

    doc = Document(
        entity_id=entity.id,
        document_type=DocumentType.PHOTO_EVIDENCE,
        title="Foto de anomalia RS3",
        file_name="foto_teste.png",
        file_path=str(photo_path),
        mime_type="image/png",
        file_size_bytes=len(img_bytes),
        sha256_hash=hashlib.sha256(img_bytes).hexdigest(),
        extraction_status=ExtractionStatus.NOT_APPLICABLE,
    )
    db_session.add(doc)
    db_session.commit()

    resp = client.get(f"/api/v1/documents/{doc.id}/download")
    assert resp.status_code == 200
    assert resp.content == img_bytes


def test_download_legacy_relative_and_cross_os_paths(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    anomalies_dir = tmp_path / "anomalies"
    anomalies_dir.mkdir(parents=True, exist_ok=True)
    img_bytes = b"\xff\xd8\xff\xe0fake-jpeg-bytes"
    (anomalies_dir / "legado.jpg").write_bytes(img_bytes)

    from app.modules.documents.models import Document, DocumentType, ExtractionStatus
    from app.modules.organizations.models import Entity

    entity = Entity(name="Entidade Legado", tax_id="509111223")
    db_session.add(entity)
    db_session.flush()

    for legacy_path in ("uploads/anomalies/legado.jpg", "/tmp/uploads/anomalies/legado.jpg"):
        doc = Document(
            entity_id=entity.id,
            document_type=DocumentType.PHOTO_EVIDENCE,
            title="Foto legado",
            file_name="legado.jpg",
            file_path=legacy_path,
            mime_type="image/jpeg",
            file_size_bytes=len(img_bytes),
            sha256_hash=hashlib.sha256(img_bytes).hexdigest(),
            extraction_status=ExtractionStatus.NOT_APPLICABLE,
        )
        db_session.add(doc)
        db_session.commit()

        resp = client.get(f"/api/v1/documents/{doc.id}/download")
        assert resp.status_code == 200
        assert resp.content == img_bytes

        inline_resp = client.get(f"/api/v1/documents/{doc.id}/download?inline=true")
        assert inline_resp.status_code == 200
        assert "inline" in inline_resp.headers["content-disposition"]


def test_local_storage_blocks_path_traversal(tmp_path):
    from app.integrations.storage import LocalStorageBackend

    storage = LocalStorageBackend(tmp_path)
    with pytest.raises(ValueError):
        storage.put("../fora.txt", b"dados")
    with pytest.raises(FileNotFoundError):
        storage.resolve_path("../fora.txt")
