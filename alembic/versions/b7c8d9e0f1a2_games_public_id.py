"""games: public UUID identifier (KI-016)

Revision ID: b7c8d9e0f1a2
Revises: f2b3c4d5e6a7
Create Date: 2026-12-06 12:00:00.000000

Итерация 79: публичный идентификатор партии вместо перебираемого `id`.

* `games.public_id` — UUID, NOT NULL, `gen_random_uuid()` (ядро PostgreSQL
  13+), UNIQUE. В API и URL отдаётся он; внутренний `games.id` остаётся
  для связей и служебных выборок.
* Backfill не нужен: `server_default` заполняет существующие строки при
  добавлении колонки, дальше значение генерирует БД.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: str | None = "f2b3c4d5e6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "games",
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
    )
    op.create_unique_constraint("uq_games_public_id", "games", ["public_id"])


def downgrade() -> None:
    op.drop_constraint("uq_games_public_id", "games", type_="unique")
    op.drop_column("games", "public_id")
