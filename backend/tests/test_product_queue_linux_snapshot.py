"""Source snapshots must not hide changed inputs or dependency images."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from tools.verification import product_queue_linux_snapshot as snapshot

BASE = "sha256:" + "1" * 64
IMAGE = "sha256:" + "2" * 64
TASK = "4bafc470-836c-4a6f-85cc-2ef69343cec0"


@pytest.mark.parametrize(
    "fault",
    (None, "source", "base", "layers", "user", "environment", "mutable_id", "task"),
)
def test_snapshot_refuses_unverified_bytes_and_environment(
    monkeypatch: pytest.MonkeyPatch, fault: str | None
) -> None:
    files = {"src/a.py": "content-digest"}
    config = {
        "User": "10001:10001",
        "Env": ["SAFE=1"],
        "WorkingDir": "/opt/gml/backend",
        "Entrypoint": None,
        "Cmd": ["python"],
    }
    original = dict(Id=BASE, Config=deepcopy(config), RootFS={"Layers": ["dependency"]})
    candidate: dict[str, Any] = dict(
        Id=IMAGE, Config=deepcopy(config), RootFS={"Layers": ["dependency", "source"]}
    )
    labels = {
        "gmi.slice": "offline-source-snapshot",
        "gmi.task": TASK,
        "gmi.base": BASE,
        "gmi.source": snapshot.fingerprint(files),
    }
    candidate["Config"]["Labels"] = labels
    if fault == "source":
        labels["gmi.source"] = "changed"
    elif fault == "base":
        labels["gmi.base"] = IMAGE
    elif fault == "layers":
        candidate["RootFS"]["Layers"] = ["changed", "source"]
    elif fault == "user":
        candidate["Config"]["User"] = "0"
    elif fault == "environment":
        candidate["Config"]["Env"] = ["UNAPPROVED=1"]
    elif fault == "mutable_id":
        candidate["Id"] = BASE
    elif fault == "task":
        labels["gmi.task"] = "00000000-0000-4000-8000-000000000000"
    monkeypatch.setattr(snapshot, "inventory", lambda _: files)
    monkeypatch.setattr(
        snapshot, "inspect", lambda value: original if value == BASE else candidate
    )
    if fault is None:
        snapshot.validate(Path("synthetic"), BASE, IMAGE, TASK)
    else:
        with pytest.raises(AssertionError):
            snapshot.validate(Path("synthetic"), BASE, IMAGE, TASK)
