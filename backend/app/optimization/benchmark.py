"""Benchmark orchestration helpers for repeatable comparison runs."""

from pathlib import Path


def validate_dataset_consistency(dataset_paths: list[Path]) -> bool:
    if not dataset_paths:
        return False
    fingerprints = []
    for path in dataset_paths:
        if not path.exists():
            return False
        import hashlib
        fingerprints.append(hashlib.sha256(path.read_bytes()).hexdigest())
    return len(set(fingerprints)) == 1

