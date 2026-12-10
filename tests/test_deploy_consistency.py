"""Testes de consistência de deploy (Vercel / local) para evitar falhas de startup."""

import ast
import builtins
from pathlib import Path
import tomllib

from fastapi.testclient import TestClient
import pytest

from app.core.exceptions import AppException
from app.modules.documents import pdf_parser

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _parse_requirements(path: Path) -> list[str]:
    entries: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        entries.append(line)
    return entries


def test_pyproject_and_requirements_are_in_sync() -> None:
    """Garante que `pyproject.toml` (usado pela Vercel) e `requirements.txt` têm as mesmas dependências."""
    pyproject_data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pyproject_deps = sorted(pyproject_data["project"]["dependencies"])
    requirements_deps = sorted(_parse_requirements(PROJECT_ROOT / "requirements.txt"))

    assert pyproject_deps == requirements_deps, (
        "Dependências divergentes entre pyproject.toml e requirements.txt! "
        "A Vercel instala a partir do pyproject.toml — mantenha ambos sincronizados."
    )


def test_pdf_parser_uses_lazy_import_for_pymupdf() -> None:
    """Garante que `pdf_parser.py` não importa `fitz`/`pymupdf` no topo (evita crash global no startup)."""
    source = (PROJECT_ROOT / "app/modules/documents/pdf_parser.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    top_level_imports: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                top_level_imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level_imports.add(node.module.split(".")[0])

    assert "fitz" not in top_level_imports
    assert "pymupdf" not in top_level_imports


def test_pdf_parser_handles_missing_pymupdf_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    """Se `pymupdf` não estiver disponível, deve retornar AppException(503) em vez de crashar o app."""
    real_import = builtins.__import__

    def fake_import(name: str, *args, **kwargs):
        if name == "pymupdf":
            raise ModuleNotFoundError("No module named 'pymupdf'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(AppException) as exc_info:
        pdf_parser.extract_report(b"%PDF-1.4\n%%EOF", "application/pdf")
    assert exc_info.value.status_code == 503


def test_app_health_and_root_boot_cleanly(client: TestClient) -> None:
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/").status_code == 200
