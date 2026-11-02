"""Immutable Linux-local source snapshot using the existing dependency image.

Only Git-visible source/fixtures are copied. No install, pull, network build
step or copy-back is performed; the measured source hash must still match.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any
from uuid import UUID

PARTS = ("src", "tools", "tests", "alembic")


def inventory(backend: Path) -> dict[str, str]:
    names = subprocess.check_output(
        [
            "git",
            "-C",
            str(backend.parent),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            *(str(Path("backend") / part) for part in PARTS),
        ],
        encoding="utf-8",
        timeout=20,
    )
    result = {}
    for name in sorted(set(names.split("\0")) - {""}):
        relative = Path(name).relative_to("backend")
        path = backend / relative
        if not path.exists():
            continue
        assert path.is_file() and not path.is_symlink()
        assert path.resolve().is_relative_to(backend.resolve())
        result[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert all(any(name.startswith(part + "/") for name in result) for part in PARTS)
    return result


def fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def inspect(image: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(
        subprocess.check_output(
            ["docker", "image", "inspect", image], encoding="utf-8", timeout=20
        )
    )[0]
    assert isinstance(result, dict)
    return result


def validate(
    backend: Path, base: str, image: str, expected_task: str | None = None
) -> None:
    original, snapshot = inspect(base), inspect(image)
    assert image == snapshot["Id"] and image.startswith("sha256:")
    labels = snapshot["Config"]["Labels"]
    assert labels["gmi.slice"] == "offline-source-snapshot"
    assert str(UUID(labels["gmi.task"])) == labels["gmi.task"]
    if expected_task is not None:
        assert labels["gmi.task"] == expected_task
    assert labels["gmi.base"] == original["Id"] == base
    assert labels["gmi.source"] == fingerprint(inventory(backend))
    layers = original["RootFS"]["Layers"]
    assert snapshot["RootFS"]["Layers"][: len(layers)] == layers
    for key in ("User", "Env", "WorkingDir", "Entrypoint", "Cmd"):
        assert snapshot["Config"].get(key) == original["Config"].get(key)


def prepare(backend: Path, directory: Path, base: str, task: UUID) -> str:
    assert directory.is_dir() and not (directory / "source-context").exists()
    original = inspect(base)
    assert original["Id"] == base
    local_reference = original["RepoTags"][0]
    assert inspect(local_reference)["Id"] == base
    files = inventory(backend)
    context = directory / "source-context"
    context.mkdir()
    for name, digest in files.items():
        destination = context / "backend" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(backend / name, destination)
        assert hashlib.sha256(destination.read_bytes()).hexdigest() == digest
    assert inventory(backend) == files
    digest = fingerprint(files)
    dockerfile = (
        "FROM "
        + local_reference
        + "\n"
        + "LABEL gmi.slice=offline-source-snapshot gmi.task="
        + str(task)
        + " gmi.base="
        + base
        + " gmi.source="
        + digest
        + "\n"
        + "USER 0\nRUN rm -rf /opt/gml/backend/src /opt/gml/backend/tools "
        + "/opt/gml/backend/tests /opt/gml/backend/alembic\n"
        + "COPY backend/ /opt/gml/backend/\nUSER 10001:10001\n"
    )
    (context / "Dockerfile").write_text(dockerfile, encoding="utf-8")
    identifier = directory / "source-image.id"
    with (directory / "source-build.log").open("wb") as log:
        subprocess.run(
            [
                "docker",
                "build",
                "--pull=false",
                "--network=none",
                "--iidfile",
                str(identifier),
                str(context),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=180,
        )
    image = identifier.read_text(encoding="utf-8").strip()
    validate(backend, base, image, str(task))
    (directory / "source-snapshot.json").write_text(
        json.dumps(
            dict(
                task=str(task),
                image=image,
                base=base,
                source_sha256=digest,
                files=files,
                dependency_changes=False,
                product_budget_changes=False,
                live_provider_calls=0,
                production_operations=0,
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return image
