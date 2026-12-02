"""Explicit-config launcher for the Music Samples FastAPI backend."""

import argparse

import uvicorn

from app.config import set_config_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Music Samples backend.")
    parser.add_argument(
        "--config",
        required=True,
        help="Path to the application TOML configuration file.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--reload", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config_path = set_config_path(args.config)

    # Import only after selecting the config because database.py initialises on import.
    from app.diagnostics import collect_diagnostics, print_diagnostics

    diagnostics = collect_diagnostics(validate=True)
    print_diagnostics(diagnostics, host=args.host, port=args.port)

    uvicorn.run(
        "app.web:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
