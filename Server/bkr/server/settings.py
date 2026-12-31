# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""Server settings, read from environment variables, secret files and a TOML file."""

import os
from functools import cache
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    SecretStr,
    model_validator,
)
from pydantic_settings import (
    BaseSettings,
    NestedSecretsSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

DEFAULT_CONFIG_FILE = Path("/etc/beaker/server.toml")
ENV_PREFIX = "BEAKER__"


class Section(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, use_attribute_docstrings=True
    )


class Database(Section):
    url: SecretStr
    """SQLAlchemy URL, for example mysql://beaker:beaker@localhost/beaker?charset=utf8"""
    pool_recycle: int = 3600
    """Seconds before a connection is replaced. MySQL closes idle connections after 8 hours."""
    pool_size: NonNegativeInt | None = None
    """Connections kept open. The SQLAlchemy default if not set."""
    max_overflow: int | None = None
    """Extra connections under load. The SQLAlchemy default if not set."""


class Web(Section):
    path_prefix: str = "/bkr/"
    """URL prefix of the web application. Empty for no prefix."""
    scheme: Literal["http", "https"] = "http"
    """Scheme of absolute URLs, for example in emails."""
    domain: str | None = None
    """Host and optional port of absolute URLs. The system hostname if not set."""
    lab_domain: str | None = None
    """Host and optional port for test machines, if they need another one than `domain`."""
    address_space_limit: PositiveInt | None = None
    """Address space limit of the web application in bytes."""
    motd_file: Path = Path("/etc/beaker/motd.xml")
    """HTML fragment shown on every page."""
    documentation_url: str = "http://beaker-project.org/docs/"
    issue_url: str = "https://github.com/beaker-project/beaker/issues/"
    reservation_policy_url: str | None = None
    """Page with the reservation policy, linked from the reserve workflow page."""


class Auth(Section):
    token_secret_key: SecretStr | None = None
    """Long random key which signs the login tokens. Changing it logs out all users.

    Generated in /var/lib/beaker if not set, which is slower.
    """
    token_timeout_minutes: PositiveInt = 360
    """Minutes until a user has to log in again."""
    cookie_httponly: bool = True
    """Hide the login cookie from JavaScript."""
    cookie_samesite: Literal["Lax", "Strict", "None"] = "Lax"
    """Which requests from other sites include the login cookie.

    "Lax" allows links to Beaker, "Strict" nothing, "None" all requests.
    """
    cookie_secure: bool = False
    """Send the login cookie only over HTTPS. Nobody can stay logged in over HTTP then."""
    autocreate_users: bool = True
    """Create an account for a user authenticated by the web server."""

    @model_validator(mode="after")
    def check_cookie(self) -> Self:
        if self.cookie_samesite == "None" and not self.cookie_secure:
            raise ValueError('cookie_samesite = "None" needs cookie_secure = true')
        return self


class Kerberos(Section):
    principal: str
    """Service principal, for example HTTP/beaker.example.com@EXAMPLE.COM"""
    keytab: Path | None = None
    """The default keytab of the system if not set."""


class OAuth2(Section):
    token_info_url: str
    client_id: str
    client_secret: SecretStr
    timeout: PositiveInt = 20


class Ldap(Section):
    uri: str
    base_dn: str = ""
    autocreate_users: bool = False
    """Create an account when a user from LDAP is first looked up."""
    timeout: PositiveInt = 20


class Mail(Section):
    enabled: bool = False
    smtp_host: str = "127.0.0.1"
    smtp_port: NonNegativeInt = 25
    sender: str = Field("root@localhost.localdomain", min_length=1)
    """From address of the emails."""


class Paths(Section):
    logs: Path = Path("/var/www/beaker/logs")
    rpms: Path = Path("/var/www/beaker/rpms")
    repos: Path = Path("/var/www/beaker/repos")
    harness: Path = Path("/var/www/beaker/harness")


class Assets(Section):
    source_dir: Path = Path("/usr/share/bkr/server/assets")
    cache_dir: Path = Path("/var/cache/beaker/assets")
    debug: bool = False
    auto_build: bool = False


class Scheduler(Section):
    pid_file: Path = Path("/var/run/beaker/beakerd.pid")
    max_running_commands: NonNegativeInt = 0
    """Limit of running power commands in each lab. 0 means no limit."""
    max_results_per_recipe: NonNegativeInt = 7500
    """0 means no limit."""
    max_logs_per_recipe: NonNegativeInt = 7500
    """0 means no limit."""
    priority_bumping: bool = True
    """Increase the priority of a recipe which matches only one system."""
    reliable_distro_tag: str | None = None
    """Distro tag for which broken system detection is active."""
    base_mac_address: str = "52:54:00:00:00:00"
    """First MAC address used for virtual systems."""
    inventory_osmajors: list[str] = [
        "RedHatEnterpriseLinux8",
        "RedHatEnterpriseLinux7",
        "RedHatEnterpriseLinux6",
        "Fedora31",
        "Fedora30",
        "Fedora29",
        "CentOS7",
        "CentOS6",
    ]
    """OS major versions for inventory jobs, in order of preference."""


class InstallOptions(Section):
    """Defaults for every installation. The distro tree, system and recipe can override them."""

    ks_meta: str = ""
    kernel_options: str = ""
    kernel_options_post: str = ""


class LogArchive(Section):
    """HTTP digest account for deleting old logs from the archive server."""

    delete_user: str
    delete_password: SecretStr


class Carbon(Section):
    host: str
    port: PositiveInt
    prefix: str = "beaker."


class OpenStack(Section):
    identity_api_url: str | None = None
    """URL of the Identity API. Turns OpenStack support on."""
    dashboard_url: str | None = None
    username: str | None = None
    password: SecretStr | None = None
    user_domain_name: str | None = None
    external_network_name: str | None = None
    """First external network found if not set."""
    create_floating_ip: bool = True


class Amq(Section):
    url: str
    cert: Path
    key: Path
    ca_certs: Path
    topic_prefix: str | None = None


class Settings(BaseSettings):
    """All settings of the Beaker server.

    A section with the default `None` turns its feature off until it is configured.
    """

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_nested_delimiter="__",
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    database: Database
    reports_database: Database | None = None
    web: Web = Web()
    auth: Auth = Auth()
    kerberos: Kerberos | None = None
    oauth2: OAuth2 | None = None
    ldap: Ldap | None = None
    mail: Mail = Mail()
    paths: Paths = Paths()
    assets: Assets = Assets()
    scheduler: Scheduler = Scheduler()
    install_options: InstallOptions = InstallOptions()
    log_archive: LogArchive | None = None
    carbon: Carbon | None = None
    openstack: OpenStack = OpenStack()
    amq: Amq | None = None
    coverage: bool = False

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            NestedSecretsSettingsSource(
                file_secret_settings,
                secrets_dir="/run/secrets",
                secrets_dir_missing="ok",
                secrets_nested_delimiter="__",
            ),
            TomlConfigSettingsSource(settings_cls, toml_file=_config_file()),
        )


def _config_file() -> Path:
    """Return the path of the TOML file."""
    configured = os.environ.get("BEAKER_CONFIG_FILE")
    if configured is None:
        return DEFAULT_CONFIG_FILE
    if not os.path.isfile(configured):
        raise FileNotFoundError(f"BEAKER_CONFIG_FILE does not exist: {configured}")
    return Path(configured)


def _check_environment() -> None:
    """Raise an error for a BEAKER__ environment variable with an unknown section."""
    for name in os.environ:
        if not name.upper().startswith(ENV_PREFIX):
            continue
        section = name[len(ENV_PREFIX) :].split("__")[0].lower()
        if section not in Settings.model_fields:
            raise ValueError(f"Unknown environment variable: {name}")


@cache
def get_settings() -> Settings:
    """Return the settings, loaded on the first call."""
    _check_environment()
    return Settings()
