from __future__ import annotations

from pathlib import Path


def ensure_io_dirs(project_root: Path) -> tuple[Path, Path]:
    """Create and return the fixed input/output directories for the project."""
    input_dir = project_root / "input"
    output_dir = project_root / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return input_dir, output_dir


def unique_output_path(output_dir: Path, file_name: str) -> Path:
    """Return a non-existing output path by appending _N before suffix if needed."""
    candidate = output_dir / file_name
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        next_candidate = output_dir / f"{stem}_{counter}{suffix}"
        if not next_candidate.exists():
            return next_candidate
        counter += 1
