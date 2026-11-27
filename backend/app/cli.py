"""Command-line interface for music-samples."""

import argparse

from app.workflow import run_ingest_workflow


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Process and ingest audio samples."
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    subparsers.add_parser(
        "ingest",
        help="Ingest audio files from the configured inbox.",
    )

    args = parser.parse_args()

    if args.command == "ingest":
        result = run_ingest_workflow()

        print(f"Status: {result.status}")
        print(f"Files processed: {len(result.files)}")

        if result.persistence is not None:
            print(
                "Sessions created:",
                result.persistence["created_sessions"],
            )
            print(
                "Samples created:",
                result.persistence["created_samples"],
            )
            print(
                "Existing samples:",
                result.persistence["existing_samples"],
            )


if __name__ == "__main__":
    main()