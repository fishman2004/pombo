import json
import zipfile
from datetime import datetime

import pytest

from pombo import desinstalar


@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "Pombo"
    (d / "historico").mkdir(parents=True)
    (d / "cadastro.json").write_text(json.dumps({"settings": {"history_dir": str(tmp_path / "rede")}}), encoding="utf-8")
    (d / "historico" / "2026-12.csv").write_text("a;b\n", encoding="utf-8")
    (d / "pombo.log").write_text("log", encoding="utf-8")
    monkeypatch.setenv("POMBO_DADOS", str(d))
    return d


def test_info_mentions_external_history(data, capsys, tmp_path):
    assert desinstalar.main(["info"]) == 0
    out = capsys.readouterr().out
    assert str(data) in out and str(tmp_path / "rede") in out


def test_backup_zip_has_data_without_logs(data, tmp_path):
    z = desinstalar.make_backup_zip(data, tmp_path / "desk", datetime(2026, 12, 7, 17, 5))
    assert z.name == "Pombo - copia 2026-12-07 1705.zip"
    assert sorted(zipfile.ZipFile(z).namelist()) == ["cadastro.json", "historico/2026-12.csv"]


def test_remove_data_only_pombo_folders(data, tmp_path):
    assert desinstalar.remove_data(data) and not data.exists()
    assert desinstalar.remove_data(data) is False
    other = tmp_path / "Documentos"
    other.mkdir()
    with pytest.raises(ValueError):
        desinstalar.remove_data(other)
    assert other.exists()


def test_unknown_command_shows_help(data, capsys):
    assert desinstalar.main([]) == 2
