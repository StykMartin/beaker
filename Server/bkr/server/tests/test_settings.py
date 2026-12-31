# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import pytest
from pydantic import ValidationError

from bkr.server.database import create_database_engine
from bkr.server.settings import get_settings


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "server.toml"
    path.write_text('[database]\nurl = "sqlite://"\n')
    monkeypatch.setenv("BEAKER_CONFIG_FILE", str(path))
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


def add(path, text):
    path.write_text(path.read_text() + text)


def test_defaults(config_file):
    settings = get_settings()
    assert settings.auth.token_timeout_minutes == 360
    assert settings.ldap is None


def test_environment_overrides_one_key_of_a_section(config_file, monkeypatch):
    add(config_file, '[ldap]\nuri = "ldap://file"\ntimeout = 5\n')
    monkeypatch.setenv("BEAKER__LDAP__URI", "ldap://env")
    settings = get_settings()
    assert settings.ldap.uri == "ldap://env"
    assert settings.ldap.timeout == 5


def test_environment_without_a_file(monkeypatch, tmp_path):
    monkeypatch.delenv("BEAKER_CONFIG_FILE", raising=False)
    monkeypatch.setattr("bkr.server.settings.DEFAULT_CONFIG_FILE", tmp_path / "missing.toml")
    monkeypatch.setenv("BEAKER__DATABASE__URL", "sqlite://")
    get_settings.cache_clear()
    assert get_settings().database.url.get_secret_value() == "sqlite://"
    get_settings.cache_clear()


@pytest.mark.parametrize(
    "text",
    [
        "[ldpa]\n",
        '[ldap]\nuri = "ldap://x"\ntimeuot = 5\n',
        "[ldap]\ntimeout = 5\n",
        '[auth]\ntoken_timeout_minutes = "abc"\n',
        '[auth]\ncookie_samesite = "None"\n',
    ],
)
def test_invalid_file(config_file, text):
    add(config_file, text)
    with pytest.raises(ValidationError):
        get_settings()


@pytest.mark.parametrize("name", ["BEAKER__LDPA__URI", "BEAKER__MAIL__SENDR"])
def test_unknown_environment_variable(config_file, monkeypatch, name):
    monkeypatch.setenv(name, "x")
    with pytest.raises(ValueError):
        get_settings()


def test_missing_config_file(config_file, monkeypatch):
    monkeypatch.setenv("BEAKER_CONFIG_FILE", "/missing.toml")
    with pytest.raises(FileNotFoundError):
        get_settings()


def test_passwords_are_hidden(config_file):
    add(config_file, '[log_archive]\ndelete_user = "u"\ndelete_password = "hunter2"\n')
    assert "hunter2" not in repr(get_settings())


def test_passwords_are_hidden_in_errors(config_file):
    add(config_file, '[log_archive]\ndelete_user = "u"\ndelete_password = 8675309\n')
    with pytest.raises(ValidationError) as error:
        get_settings()
    assert "8675309" not in str(error.value)


def test_no_connection_pool_options_for_sqlite(config_file):
    engine = create_database_engine(get_settings().database)
    with engine.connect():
        pass
