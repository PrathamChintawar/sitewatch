from pathlib import Path

import pytest

from app.storage.disk import DiskStorage


def test_disk_storage_saves_loads_and_deletes_bytes(tmp_path: Path) -> None:
    storage = DiskStorage(tmp_path / "snapshots")

    assert storage.load("monitor/snapshot.json.gz") is None
    storage.save("monitor/snapshot.json.gz", b"snapshot")
    assert storage.load("monitor/snapshot.json.gz") == b"snapshot"
    assert storage.delete("monitor/snapshot.json.gz")
    assert storage.load("monitor/snapshot.json.gz") is None
    assert not storage.delete("monitor/snapshot.json.gz")


@pytest.mark.parametrize(
    "key",
    ["", "../outside", "monitor/../outside", "/absolute", "monitor\\snapshot"],
)
def test_disk_storage_rejects_unsafe_keys(tmp_path: Path, key: str) -> None:
    storage = DiskStorage(tmp_path / "snapshots")

    with pytest.raises(ValueError):
        storage.save(key, b"data")
