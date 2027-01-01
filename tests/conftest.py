import pytest
import config


@pytest.fixture(autouse=True)
def isolated_analysis_cache(tmp_path, monkeypatch):
    """Run each test independently of the project cache."""
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
