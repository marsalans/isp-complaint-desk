import pytest

from desk.config import SettingMissing, require


def test_missing_database_url_gives_one_clear_sentence(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SettingMissing) as error:
        require("DATABASE_URL")
    message = str(error.value)
    assert message.startswith("DATABASE_URL is missing.")
    assert "\n" not in message


def test_check_db_prints_sentence_not_traceback(monkeypatch, capsys):
    from scripts import check_db

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert check_db.main() == 1
    output = capsys.readouterr().out
    assert output.startswith("DATABASE_URL is missing.")
    assert "Traceback" not in output
