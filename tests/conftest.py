import pytest
import config


@pytest.fixture(autouse=True)
def isolated_analysis_cache(tmp_path, monkeypatch):
    """Setiap tes menghitung sendiri, tanpa membaca cache proyek."""
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
