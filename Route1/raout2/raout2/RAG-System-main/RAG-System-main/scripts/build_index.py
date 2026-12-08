"""Build or update the ChromaDB index from the local admissions datasets."""

from __future__ import annotations

import argparse
import json

from rag.config import get_settings
from rag.pipeline import SVURagPipeline


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build or update the SVU/SVNU admissions ChromaDB index."
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Upsert current dataset chunks without removing existing records.",
    )
    args = parser.parse_args()

    settings = get_settings()
    print("SVU/SVNU RAG index builder")
    print(f"Dataset          : {settings.data_dir}")
    print(f"ChromaDB         : {settings.chroma_db_dir}")
    print(f"Collection       : {settings.chroma_collection_name}")
    print(f"Embedding model  : {settings.embedding_model_name}")
    print(f"Index behavior   : {'append/update' if args.append else 'replace existing index'}")

    pipeline = SVURagPipeline(settings=settings)
    mode = "vector" if pipeline.embedder.available else "BM25 (model-free)"
    print(f"Retrieval mode   : {mode}")
    summary = pipeline.build_index(reset=not args.append)
    stats = pipeline.indexer.get_stats()

    print("\nIndex build completed.")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\nCollection summary")
    print(
        json.dumps(
            {
                "collection_name": stats["collection_name"],
                "total_chunks": stats["total_chunks"],
                "unique_colleges": stats["unique_colleges"],
                "university_types": stats["university_types"],
                "student_types": stats["student_types"],
                "source_files": stats["source_files"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
