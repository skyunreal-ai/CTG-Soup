"""Add the per-signin coin reward column."""

from sqlalchemy import text
from sqlalchemy.engine import Engine


def ensure_signin_coin_schema(engine: Engine, dry_run: bool = False) -> tuple[str, ...]:
    statements = (
        "ALTER TABLE signin_records ADD COLUMN IF NOT EXISTS coins_earned INTEGER NOT NULL DEFAULT 0",
    )
    if dry_run:
        return statements
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    return statements
