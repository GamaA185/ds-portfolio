"""Ponto de entrada mínimo do pipeline."""

from project_pkg.config import PathsConfig


def run_pipeline() -> dict[str, str]:
    paths = PathsConfig()
    return {"status": "ok", "root": str(paths.root_dir)}


def main() -> None:
    result = run_pipeline()
    print(f"Pipeline executado: {result}")


if __name__ == "__main__":
    main()
