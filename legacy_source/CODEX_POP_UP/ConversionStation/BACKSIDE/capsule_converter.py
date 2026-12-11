"""Convert a whole folder into a resumable, provenance-backed Markdown capsule."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

STATION = Path(__file__).resolve().parent.parent
ENGINE_SRC = STATION / "BACKSIDE" / "ENGINES" / "conversion_engine" / "src"
sys.path.insert(0, str(ENGINE_SRC))

from theophysics_conversion.convert import convert  # noqa: E402
from theophysics_conversion.models import ConversionConfig  # noqa: E402

PRESERVED = STATION / "BACKSIDE" / "PRESERVED_ORIGINALS"
DEFAULT_CAPSULES = STATION / "OUTBOX" / "04_CAPSULES"
IGNORED_DIRS = {".git", ".venv", "node_modules", "__pycache__", "outbox", "backside"}
MANIFEST_FIELDS = [
    "source_path", "relative_source_path", "source_sha256", "source_bytes",
    "output_path", "output_sha256", "status", "warnings", "converted_at",
]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest().upper()


def safe_name(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    return value or "Untitled"


def iter_files(source: Path, extensions: set[str]) -> list[Path]:
    if source.is_file():
        return [source] if not extensions or source.suffix.lower() in extensions else []
    found: list[Path] = []
    for root, dirs, names in os.walk(source):
        dirs[:] = [name for name in dirs if name.casefold() not in IGNORED_DIRS]
        for name in names:
            path = Path(root, name)
            if name == ".gitkeep" or path.is_symlink():
                continue
            if not extensions or path.suffix.lower() in extensions:
                found.append(path)
    return sorted(found, key=lambda item: str(item).casefold())


def read_manifest(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return {row["source_sha256"].upper(): row for row in csv.DictReader(handle)}


def write_manifest(path: Path, rows: dict[str, dict[str, str]]) -> None:
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows.values(), key=lambda row: row["relative_source_path"].casefold()))
    os.replace(temp, path)


def preserve(path: Path, source_hash: str) -> Path:
    folder = PRESERVED / source_hash.lower()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / safe_name(path.name)
    if not target.exists():
        target.write_bytes(path.read_bytes())
    elif digest(target) != source_hash:
        raise RuntimeError(f"Preservation collision: {target}")
    return target


def frontmatter(path: Path, source_hash: str, relative: Path) -> str:
    quoted_source = json.dumps(str(path), ensure_ascii=False)
    quoted_relative = json.dumps(relative.as_posix(), ensure_ascii=False)
    return (
        "---\n"
        "derivative_type: \"capsule_markdown_conversion\"\n"
        f"source_path: {quoted_source}\n"
        f"relative_source_path: {quoted_relative}\n"
        f"source_sha256: \"{source_hash}\"\n"
        f"conversion_date: \"{datetime.now().date().isoformat()}\"\n"
        "review_status: \"REVIEW\"\n"
        "boundary: \"Derived text only. The preserved source and manifest are authoritative.\"\n"
        "---\n\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert every supported file in a folder into one resumable capsule.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--name", help="Capsule folder name when --output is omitted.")
    parser.add_argument("--output", type=Path, help="Exact capsule destination; created additively.")
    parser.add_argument("--extensions", default="", help="Comma-separated filter, for example: .html,.htm")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    if not source.exists():
        parser.error(f"Source not found: {source}")
    extensions = {item.strip().lower() for item in args.extensions.split(",") if item.strip()}
    extensions = {item if item.startswith(".") else f".{item}" for item in extensions}
    capsule_name = safe_name(args.name or f"{source.stem}_CAPSULE_{datetime.now().date().isoformat()}")
    capsule = args.output.expanduser().resolve() if args.output else DEFAULT_CAPSULES / capsule_name
    files_dir = capsule / "FILES"
    review_dir = capsule / "90_NEEDS_REVIEW"
    manifest_path = capsule / "CAPSULE_MANIFEST.csv"
    capsule.mkdir(parents=True, exist_ok=True)
    files_dir.mkdir(parents=True, exist_ok=True)
    review_dir.mkdir(parents=True, exist_ok=True)
    PRESERVED.mkdir(parents=True, exist_ok=True)

    rows = read_manifest(manifest_path)
    candidates = iter_files(source, extensions)
    config = ConversionConfig(
        export_root=capsule,
        state_root=STATION / "BACKSIDE" / "STATE",
        markitdown_enabled=True,
        whisper_enabled=False,
    )
    counts = {"converted": 0, "already_converted": 0, "duplicate_hash": 0, "review_required": 0, "failed": 0}
    seen_this_run: set[str] = set()
    print(f"Capsule: {capsule}")
    print(f"Sources: {len(candidates)}")

    for index, path in enumerate(candidates, 1):
        relative = Path(path.name) if source.is_file() else path.relative_to(source)
        source_hash = digest(path)
        prior = rows.get(source_hash)
        if prior and prior.get("status") == "converted" and Path(prior.get("output_path", "")).exists():
            counts["already_converted"] += 1
            continue
        if source_hash in seen_this_run:
            counts["duplicate_hash"] += 1
            continue
        seen_this_run.add(source_hash)
        print(f"[{index}/{len(candidates)}] {relative}", flush=True)
        converted_at = datetime.now(timezone.utc).isoformat()
        try:
            preserve(path, source_hash)
            result = convert(path, config=config)
            if not result.markdown.strip():
                review = review_dir / f"{safe_name(path.stem)}__{source_hash[:10].lower()}.review.txt"
                review.write_text(
                    f"Source: {path}\nSHA-256: {source_hash}\nWarnings: {'; '.join(result.warnings) or 'No Markdown returned.'}\n",
                    encoding="utf-8",
                )
                status = "review_required"
                output = review
            else:
                parent = Path(*(safe_name(part) for part in relative.parent.parts))
                output = files_dir / parent / f"{safe_name(path.stem)}__{source_hash[:10].lower()}.md"
                output.parent.mkdir(parents=True, exist_ok=True)
                if not output.exists():
                    output.write_text(frontmatter(path, source_hash, relative) + result.markdown, encoding="utf-8")
                status = "converted"
            rows[source_hash] = {
                "source_path": str(path),
                "relative_source_path": relative.as_posix(),
                "source_sha256": source_hash,
                "source_bytes": str(path.stat().st_size),
                "output_path": str(output),
                "output_sha256": digest(output),
                "status": status,
                "warnings": "; ".join(result.warnings),
                "converted_at": converted_at,
            }
            counts[status] += 1
        except Exception as exc:
            review = review_dir / f"{safe_name(path.stem)}__{source_hash[:10].lower()}.review.txt"
            review.write_text(f"Source: {path}\nSHA-256: {source_hash}\nError: {type(exc).__name__}: {exc}\n", encoding="utf-8")
            rows[source_hash] = {
                "source_path": str(path), "relative_source_path": relative.as_posix(),
                "source_sha256": source_hash, "source_bytes": str(path.stat().st_size),
                "output_path": str(review), "output_sha256": digest(review), "status": "failed",
                "warnings": f"{type(exc).__name__}: {exc}", "converted_at": converted_at,
            }
            counts["failed"] += 1
        if index % 25 == 0:
            write_manifest(manifest_path, rows)

    write_manifest(manifest_path, rows)
    (capsule / "CAPSULE_SUMMARY.json").write_text(
        json.dumps({"source": str(source), "capsule": str(capsule), "extensions": sorted(extensions),
                    "counts": counts, "manifest_rows": len(rows), "finished_at": datetime.now(timezone.utc).isoformat()},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (capsule / "README.md").write_text(
        "\n".join(
            [
                f"# {capsule.name}",
                "",
                "A source-preserving Markdown conversion capsule created by ConversionStation.",
                "",
                f"- Source: `{source}`",
                f"- Unique manifest records: {len(rows)}",
                f"- Converted in this run: {counts['converted']}",
                f"- Already complete: {counts['already_converted']}",
                f"- Needs review: {counts['review_required'] + counts['failed']}",
                "- Originals: preserved by SHA-256 under `ConversionStation/BACKSIDE/PRESERVED_ORIGINALS`",
                "",
                "`FILES` contains Markdown derivatives. `CAPSULE_MANIFEST.csv` is the source-to-output ledger. "
                "Anything that could not yield trustworthy text is isolated in `90_NEEDS_REVIEW`.",
                "",
                "Re-running the same source and destination resumes by source hash and does not overwrite completed output.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps(counts, sort_keys=True))
    print(f"Manifest: {manifest_path}")
    return 1 if counts["failed"] or counts["review_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
