"""Command-line interface for music-samples."""

import argparse
import os


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Process and manage music samples."
    )

    parser.add_argument(
        "--env",
        default="dev",
        help="Environment to use, for example dev, test or prod.",
    )

    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Run without asking for confirmation.",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    ingest_parser = subparsers.add_parser(
        "ingest",
        help="Ingest audio files from the configured inbox.",
    )

    ingest_parser.add_argument(
        "--keep-source",
        action="store_true",
        help="Copy files to the library but leave the originals in the inbox.",
    )

    args = parser.parse_args()

    # Environment must be selected before importing modules that
    # initialise configuration or the database.
    os.environ["MUSIC_SAMPLES_ENV"] = args.env

    from app.config import get_default_config_path, load_config
    from app.workflow import run_ingest_workflow

    config = load_config()
    config_path = get_default_config_path()

    print()
    print(f"Environment: {args.env}")
    print(f"Config:      {config_path}")
    print(f"Database:    {config['database']['url']}")
    print(f"Inbox:       {config['storage']['inbox']}")
    print(f"Library:     {config['storage']['library']}")
    print()

    if not args.yes:
        answer = input("Continue? [y/N] ").strip().lower()

        if answer not in ("y", "yes"):
            print("Cancelled.")
            return

    if args.command == "ingest":
        if args.keep_source:
            print(
                "WARNING: --keep-source enabled.\n"
                "Files will be copied to the library but WILL REMAIN in the inbox."
            )
            print()

        result = run_ingest_workflow(
            keep_source=args.keep_source,
        )

        print()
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