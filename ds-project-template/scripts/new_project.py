"""Instancia um novo projeto a partir do ds-project-template sem dependências externas."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

IGNORED_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", "build"}
TEXT_SUFFIXES = {
    ".py",
    ".toml",
    ".md",
    ".yml",
    ".yaml",
    ".ps1",
    ".sql",
    ".txt",
    ".gitignore",
    "",
}


def validate_package_name(name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError(f"Nome de pacote inválido '{name}'. Use snake_case (ex.: macro_nowcast).")
    return name


def scaffold_project(project_slug: str, package_name: str, output_root: Path) -> Path:
    validate_package_name(package_name)
    template_dir = Path(__file__).resolve().parents[1]
    target_dir = output_root / project_slug

    if target_dir.exists():
        raise FileExistsError(f"O diretório de destino já existe: {target_dir}")

    def ignore_func(_dir: str, names: list[str]) -> set[str]:
        return {n for n in names if n in IGNORED_DIRS or n == "scripts"}

    shutil.copytree(template_dir, target_dir, ignore=ignore_func)

    old_pkg_dir = target_dir / "src" / "project_pkg"
    new_pkg_dir = target_dir / "src" / package_name
    if old_pkg_dir.exists():
        old_pkg_dir.rename(new_pkg_dir)

    for file_path in target_dir.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix not in TEXT_SUFFIXES and file_path.name not in {
            "Makefile",
            "Dockerfile",
            ".gitignore",
        }:
            continue
        content = file_path.read_text(encoding="utf-8")
        updated = content.replace("ds-project-template", project_slug).replace(
            "project_pkg", package_name
        )
        if updated != content:
            file_path.write_text(updated, encoding="utf-8")

    return target_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cria um novo projeto de Data Science a partir do ds-project-template."
    )
    parser.add_argument(
        "project_slug", help="Nome da pasta/repositório (ex.: 02-brazil-macro-nowcast)"
    )
    parser.add_argument(
        "package_name", help="Nome do pacote Python em snake_case (ex.: macro_nowcast)"
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Diretório pai onde o projeto será criado (padrão: pasta ds-portfolio).",
    )
    args = parser.parse_args()

    created = scaffold_project(args.project_slug, args.package_name, args.output_root)
    print(f"Projeto criado com sucesso em: {created}")


if __name__ == "__main__":
    main()
