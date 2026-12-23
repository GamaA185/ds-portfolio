from project_pkg.config import PathsConfig
from project_pkg.pipeline import run_pipeline


def test_pipeline_smoke() -> None:
    paths = PathsConfig()
    assert paths.root_dir.exists()
    result = run_pipeline()
    assert result["status"] == "ok"
