"""Bronze (ingestion) layer: discover partition files and read raw JSONL lines."""

from __future__ import annotations

import re
from pathlib import Path

from medallion_pipeline.models import RawEvent

PARTITION_FILENAME_RE = re.compile(r"^partition-(\d+)\.jsonl$")


def discover_partition_files(input_dir: str | Path) -> list[tuple[int, Path]]:
    """Return `(partition_number, path)` sorted by numeric partition id ascending."""
    base = Path(input_dir)
    if not base.exists() or not base.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {base}")

    discovered: list[tuple[int, Path]] = []
    for entry in base.iterdir():
        if not entry.is_file():
            continue
        match = PARTITION_FILENAME_RE.match(entry.name)
        if match:
            discovered.append((int(match.group(1)), entry))

    discovered.sort(key=lambda item: item[0])
    return discovered


def ingest_raw_events(input_dir: str | Path, run_id: str) -> list[RawEvent]:
    """Read non-blank lines from all `partition-<N>.jsonl` files in deterministic order."""
    events: list[RawEvent] = []
    for partition_num, file_path in discover_partition_files(input_dir):
        with file_path.open("r", encoding="utf-8") as handle:
            for line_number, raw_line in enumerate(handle, start=1):
                stripped = raw_line.rstrip("\r\n")
                if not stripped.strip():
                    continue
                events.append(
                    RawEvent(
                        run_id=run_id,
                        source_partition=partition_num,
                        line_number=line_number,
                        raw_line=stripped,
                    )
                )
    return events
