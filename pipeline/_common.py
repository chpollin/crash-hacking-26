"""Shared paths and file helpers for the Place-and-Time pipeline stages.

Regime: flat script pipeline (python-style, references/scripts.md), run from
`pipeline/run.py`; the repository has no manifest yet, so the stages use the
standard library only and import `openai` lazily inside the extract client.
Core functions return data and print nothing; the runner prints.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import unicodedata
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "data" / "spacetime"
GRAPH_OUT = REPO / "data" / "graph"


def sample_out(sample: str) -> Path:
    """Stage output directory of one sample, `data/spacetime/<sample>/`."""
    return OUT / sample


def display_path(path: Path) -> str:
    """Repository-relative POSIX path for reports; the bare name outside the repository (tests)."""
    return path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else path.name


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(value: object) -> str:
    """Key-sorted compact JSON, the input of every content hash."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def slugify(label: str) -> str:
    """ASCII slug: NFKD-folded, umlauts expanded, lowercase, hyphen-joined."""
    text = label.replace("ß", "ss")
    for umlaut, ascii_ in (
        ("ä", "ae"),
        ("ö", "oe"),
        ("ü", "ue"),
        ("Ä", "Ae"),
        ("Ö", "Oe"),
        ("Ü", "Ue"),
    ):
        text = text.replace(umlaut, ascii_)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def read_jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def write_atomic(path: Path, text: str) -> None:
    """Write a whole file via a temporary sibling and replace the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        Path(temporary).replace(path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def write_jsonl(path: Path, rows: Iterable[dict]) -> int:
    """Stream rows as JSON lines via a temporary sibling, so S3 never sits in memory as text."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    count = 0
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False))
                handle.write("\n")
                count += 1
        Path(temporary).replace(path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return count


def export_date(
    headers: Path = REPO / "data" / "raw" / "records_export_full.headers.txt",
) -> str:
    """ISO date of the nightly export: its HTTP Last-Modified, else the file's mtime.

    The Last-Modified header (Thu, 26 Nov 2026 00:03:20 GMT) states when
    Kulturpool wrote the export, which is the state of every record in the
    samples; it serves as each record's retrieval date (`kp:retrieved`).
    """
    if headers.exists():
        for line in headers.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition(":")
            if name.strip().lower() == "last-modified":
                return parsedate_to_datetime(value.strip()).astimezone(UTC).isoformat(timespec="seconds")
    export = headers.with_name("records_export_full.tar.gz")
    if export.exists():
        return datetime.fromtimestamp(export.stat().st_mtime, UTC).isoformat(timespec="seconds")
    raise SystemExit(f"FEHLER neither {headers} nor the export exists; run scripts/sample.py first.")


def write_json(path: Path, value: object) -> None:
    write_atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")
