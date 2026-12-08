"""Build the national-only ChromaDB index."""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
os.environ["DATA_DIR"] = str(PACKAGE_DIR / "data")
os.environ["CHROMA_DB_DIR"] = str(PACKAGE_DIR / "chroma_db")
os.environ["CHROMA_COLLECTION_NAME"] = "svnu_national_admissions"

from scripts.build_index import main  # noqa: E402


if __name__ == "__main__":
    main()
