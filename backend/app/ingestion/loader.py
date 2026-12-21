"""Document loader for reading raw files from disk or upload streams."""

from pathlib import Path


def load_directory(directory: Path, extensions: set[str]) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in extensions)

