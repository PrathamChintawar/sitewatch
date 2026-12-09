import os
import tempfile
from pathlib import Path

from app.storage.base import Storage


class DiskStorage(Storage):
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path_for(self, key: str) -> Path:
        if not key or "\\" in key:
            raise ValueError("Storage keys must be non-empty relative paths")
        parts = key.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ValueError("Storage keys must not contain empty or traversal parts")

        root = self.root.resolve()
        path = self.root.joinpath(*parts).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Storage key resolves outside the storage root")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(data)
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

    def load(self, key: str) -> bytes | None:
        path = self._path_for(key)
        if not path.exists():
            return None
        return path.read_bytes()

    def delete(self, key: str) -> bool:
        path = self._path_for(key)
        if not path.exists():
            return False
        path.unlink()
        return True
