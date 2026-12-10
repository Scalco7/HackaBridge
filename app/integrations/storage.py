"""Camada de abstração de armazenamento de arquivos (Storage).

Segue `ARCHITECTURE.md` (seção 2.7): mantém os módulos de domínio desacoplados
do destino físico dos arquivos. Por padrão utiliza `LocalStorageBackend`, mas
a interface `StorageBackend` permite acoplar facilmente Object Storage (S3/R2)
no futuro sem alterar routers nem regras de negócio.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path, PurePosixPath
from typing import Protocol

from app.core.config import settings

KNOWN_SUBFOLDERS = ("documents", "anomalies")


@dataclass(frozen=True, slots=True)
class StoredObject:
    """Metadados retornados ao persistir um objeto no storage."""

    key: str
    path: Path
    size_bytes: int
    sha256_hash: str


class StorageBackend(Protocol):
    """Contrato comum para provedores de armazenamento de arquivos."""

    def put(self, key: str, content: bytes, *, exclusive: bool = True) -> StoredObject:
        """Grava o conteúdo sob uma chave lógica relativa e retorna metadados."""

    def resolve_path(self, stored_ref: str) -> Path:
        """Resolve uma chave lógica (ou caminho legado) para um arquivo existente."""

    def exists(self, stored_ref: str) -> bool:
        """Indica se o arquivo referenciado existe no storage."""

    def read_bytes(self, stored_ref: str) -> bytes:
        """Lê os bytes do arquivo referenciado."""


def normalize_storage_key(key: str) -> str:
    """Normaliza uma chave lógica para formato POSIX relativo seguro."""
    cleaned = key.replace("\\", "/").strip().lstrip("/")
    if not cleaned:
        raise ValueError("Chave de armazenamento vazia.")
    pure = PurePosixPath(cleaned)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"Chave de armazenamento inválida: {key!r}")
    return pure.as_posix()


class LocalStorageBackend:
    """Armazenamento em disco local ancorado em `settings.resolved_uploads_dir`.

    Suporta:
    - Chaves lógicas portáveis (ex.: `documents/<uuid>.pdf`, `anomalies/<uuid>.jpg`)
    - Compatibilidade retroativa com caminhos legados gravados anteriormente no banco
      (ex.: `uploads/anomalies/<hex>.jpg` ou caminhos absolutos apontando para `uploads/`).
    """

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _safe_join(self, relative_key: str) -> Path:
        normalized = normalize_storage_key(relative_key)
        candidate = (self.root / normalized).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValueError(f"Caminho fora do diretório de uploads: {relative_key!r}")
        return candidate

    def put(self, key: str, content: bytes, *, exclusive: bool = True) -> StoredObject:
        normalized = normalize_storage_key(key)
        target = self._safe_join(normalized)
        target.parent.mkdir(parents=True, exist_ok=True)
        if exclusive:
            with target.open("xb") as file_obj:
                file_obj.write(content)
        else:
            target.write_bytes(content)
        return StoredObject(
            key=normalized,
            path=target,
            size_bytes=len(content),
            sha256_hash=hashlib.sha256(content).hexdigest(),
        )

    def _candidate_paths(self, stored_ref: str) -> list[Path]:
        raw = stored_ref.strip()
        if not raw:
            return []

        candidates: list[Path] = []
        posix_raw = raw.replace("\\", "/")

        # 1. Caminho absoluto (ex.: registros legados do mesmo computador ou de testes)
        raw_path = Path(raw)
        if raw_path.is_absolute():
            resolved = raw_path.resolve()
            if resolved.is_relative_to(self.root):
                candidates.append(resolved)
        else:
            # 2. Chave lógica moderna (ex.: `documents/<id>.pdf`, `anomalies/<id>.jpg`)
            try:
                candidates.append(self._safe_join(posix_raw))
            except ValueError:
                pass

            # 3. Caminho relativo legado com prefixo `uploads/` (ex.: `uploads/anomalies/<hex>.jpg`)
            trimmed = posix_raw.lstrip("./")
            if trimmed.startswith("uploads/"):
                stripped = trimmed[len("uploads/") :]
                try:
                    candidates.append(self._safe_join(stripped))
                except ValueError:
                    pass

        # 4. Fallback seguro para caminhos legados de outra pasta/máquina que contenham
        #    `<subfolder>/<arquivo>` (ex.: `/tmp/uploads/anomalies/abc.jpg`)
        parts = [part for part in posix_raw.split("/") if part]
        for subfolder in KNOWN_SUBFOLDERS:
            if subfolder in parts:
                idx = len(parts) - 1 - parts[::-1].index(subfolder)
                if idx + 1 < len(parts):
                    rel_tail = "/".join(parts[idx:])
                    try:
                        candidates.append(self._safe_join(rel_tail))
                    except ValueError:
                        pass

        # Remove duplicados preservando a ordem de prioridade
        unique: list[Path] = []
        seen: set[Path] = set()
        for item in candidates:
            if item not in seen:
                seen.add(item)
                unique.append(item)
        return unique

    def resolve_path(self, stored_ref: str) -> Path:
        for candidate in self._candidate_paths(stored_ref):
            if candidate.is_relative_to(self.root) and candidate.is_file():
                return candidate
        raise FileNotFoundError(f"Arquivo não encontrado no storage local: {stored_ref!r}")

    def exists(self, stored_ref: str) -> bool:
        try:
            self.resolve_path(stored_ref)
            return True
        except FileNotFoundError:
            return False

    def read_bytes(self, stored_ref: str) -> bytes:
        return self.resolve_path(stored_ref).read_bytes()


def get_storage_backend() -> LocalStorageBackend:
    """Retorna o backend de armazenamento configurado para o ambiente atual."""
    return LocalStorageBackend(settings.resolved_uploads_dir)
