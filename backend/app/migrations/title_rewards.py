"""Add the coin balance and per-award reward claim timestamp."""

from sqlalchemy import text
from sqlalchemy.engine import Engine


def ensure_title_reward_schema(engine: Engine, dry_run: bool = False) -> tuple[str, ...]:
    statements = (
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS coins INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE title_awards ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMP",
    )
    if dry_run:
        return statements
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    return statements
