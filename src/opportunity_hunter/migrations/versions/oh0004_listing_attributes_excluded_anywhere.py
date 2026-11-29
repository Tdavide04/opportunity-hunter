"""Item-page attributes on Listing; Search Profile terms excluded anywhere (title, platform and description).

Both columns default to empty: existing rows keep matching as before.

Revision ID: oh0004
Revises: oh0003
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "oh0004"
down_revision: str | None = "oh0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(
        """
        ALTER TABLE listing ADD COLUMN attributes jsonb NOT NULL DEFAULT '{}';
        ALTER TABLE search_profile ADD COLUMN excluded_anywhere text[] NOT NULL DEFAULT '{}';
        """
    )


def downgrade() -> None:
    op.drop_column("search_profile", "excluded_anywhere")
    op.drop_column("listing", "attributes")
