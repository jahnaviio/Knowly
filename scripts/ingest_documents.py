"""Ingest all supported sample documents through the Knowly indexer."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings
from backend.app.services import AppServices


def main() -> int:
    settings = get_settings()
    services = AppServices(settings)
    successful = 0
    failed = 0
    chunks = 0

    for path in sorted(settings.data_raw.iterdir()):
        if path.is_file() and path.suffix.lower() in {".pdf", ".txt", ".docx"}:
            record = services.indexer.ingest_bytes(path.name, path.read_bytes())
            if record["ingestion_status"] == "indexed":
                successful += 1
                chunks += record["chunk_count"]
            else:
                failed += 1
                print(f"FAILED {path.name}: {record.get('error', 'unknown error')}")

    print(f"Successful: {successful}; Failed: {failed}; Chunks: {chunks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
