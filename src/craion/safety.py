"""Safety guards that keep every filesystem operation inside the research directory."""

from __future__ import annotations

from pathlib import Path

MARKER_FILENAME = ".craion_research_dir"


class SafetyError(RuntimeError):
    """Raised when an operation would leave the dedicated research directory."""


def _forbidden_roots() -> set[Path]:
    from craion.config import PROJECT_ROOT

    roots = {Path.home().resolve(), PROJECT_ROOT.resolve()}
    roots.update(Path(p.anchor).resolve() for p in (Path.cwd(), PROJECT_ROOT, Path.home()))
    return roots


def validate_research_directory(directory: Path) -> None:
    """Reject research directories that are too broad to be safe."""
    d = directory.resolve()
    if d in _forbidden_roots():
        raise SafetyError(
            f"Refusing to use '{d}' as research directory: it is a filesystem root, "
            "the home directory or the project root. Configure a dedicated sub-directory."
        )
    if len(d.parts) < 3:
        raise SafetyError(f"Research directory '{d}' is too close to the filesystem root")


def ensure_research_directory(directory: Path) -> Path:
    """Create the research directory (if needed) and drop a marker file in it."""
    validate_research_directory(directory)
    directory.mkdir(parents=True, exist_ok=True)
    marker = directory / MARKER_FILENAME
    if not marker.exists():
        marker.write_text(
            "This directory is a disposable CRAION research directory.\n"
            "Files here are synthetic and may be modified or deleted by experiments.\n",
            encoding="utf-8",
        )
    return directory.resolve()


def is_marked(directory: Path) -> bool:
    return (directory / MARKER_FILENAME).is_file()


def assert_inside(path: Path, research_dir: Path) -> Path:
    """Return the resolved path if it lies inside the research directory, else raise."""
    root = research_dir.resolve()
    target = path.resolve()
    if target == root or root not in target.parents:
        raise SafetyError(f"Path '{target}' is outside the research directory '{root}'")
    if not is_marked(root):
        raise SafetyError(f"Research directory '{root}' is missing its marker file {MARKER_FILENAME}")
    return target
