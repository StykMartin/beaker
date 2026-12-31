# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session, scoped_session

from bkr.server.settings import get_settings

metadata = MetaData()

_engine = None


def create_database_engine(settings):
    """Return a new SQLAlchemy engine for a database from the settings."""
    options = settings.model_dump(exclude={"url"}, exclude_none=True)
    return create_engine(settings.url.get_secret_value(), future=True, **options)


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_database_engine(get_settings().database)
    return _engine


def _make_session():
    return Session(get_engine(), future=True, autoflush=False, expire_on_commit=False)


session = scoped_session(_make_session)


def query_with_lockmode(query, mode):
    if not mode:
        return query
    if mode == "read":
        return query.with_for_update(read=True)
    if mode == "update_nowait":
        return query.with_for_update(nowait=True)
    return query.with_for_update()
