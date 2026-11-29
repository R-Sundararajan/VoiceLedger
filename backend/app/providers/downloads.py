"""Anonymous, revision-pinned model initialization with content verification."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

MANIFEST = json.loads(Path(__file__).with_name("model_files.json").read_text())


def initialize(root: Path, report=lambda *_: None) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for role, model in MANIFEST.items():
        directory = root / role
        directory.mkdir(exist_ok=True)
        for spec in model["files"]:
            destination = directory / spec["name"]
            marker = destination.with_suffix(destination.suffix + ".verified")
            identity = model["revision"] + ":" + spec.get("sha256", "")
            if (
                destination.exists()
                and marker.exists()
                and marker.read_text() == identity
            ):
                if not spec.get("bytes") or destination.stat().st_size == spec["bytes"]:
                    continue
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{spec['name']}"
            temporary = destination.with_suffix(destination.suffix + ".download")
            digest = hashlib.sha256()
            downloaded = 0
            report(role, "downloading", spec["name"], 0)
            with (
                urlopen(
                    Request(url, headers={"User-Agent": "VoiceLedger/1.0"}), timeout=60
                ) as response,
                temporary.open("wb") as output,
            ):
                while chunk := response.read(4 * 1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    report(
                        role,
                        "downloading",
                        spec["name"],
                        round(downloaded / spec.get("bytes", downloaded) * 100),
                    )
            if spec.get("bytes") and downloaded != spec["bytes"]:
                raise ValueError(f"Incomplete model file: {role}/{spec['name']}")
            if spec.get("sha256") and digest.hexdigest() != spec["sha256"]:
                temporary.unlink(missing_ok=True)
                raise ValueError(f"Model checksum mismatch: {role}/{spec['name']}")
            os.replace(temporary, destination)
            marker.write_text(identity)
        report(role, "ready", "Weights verified", 100)


if __name__ == "__main__":
    import sys

    initialize(
        Path(sys.argv[1]),
        lambda role, state, name, percent: (
            print(role, state, name, percent, flush=True)
            if percent in (0, 100)
            else None
        ),
    )
