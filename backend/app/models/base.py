"""Declarative base for all ORM models.

Uses SQLAlchemy 2.0 typed ``Mapped`` columns. Enums are stored as their string
values (plain ``String`` columns) so the schema is portable to PostgreSQL with
no enum-type migration friction.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase

from app.core.utils import new_id, now_iso


class Base(DeclarativeBase):
    pass


def gen_id() -> str:
    return new_id()


def gen_ts() -> str:
    return now_iso()
