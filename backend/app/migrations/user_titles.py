"""Add the equipped title column to users."""

from sqlalchemy import text
from sqlalchemy.engine import Engine


def ensure_user_title_schema(engine: Engine, dry_run: bool = False) -> tuple[str, ...]:
    statements = (
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS equipped_title VARCHAR(64)",
    )
    if dry_run:
        return statements
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    return statements
