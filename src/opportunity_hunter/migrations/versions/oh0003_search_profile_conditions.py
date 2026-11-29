"""Accepted Listing conditions on Search Profile (e.g. only "new" for sealed items).

Adds an array column defaulting to empty, which means any condition: existing profiles keep matching as before.

Revision ID: oh0003
Revises: oh0002
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "oh0003"
down_revision: str | None = "oh0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(
        """
        ALTER TABLE search_profile
            ADD COLUMN conditions text[] NOT NULL DEFAULT '{}',
            ADD CONSTRAINT ck_search_profile_conditions
                CHECK (conditions <@ ARRAY['new', 'like_new', 'good', 'fair', 'poor', 'not_applicable']::text[]);
        """
    )


def downgrade() -> None:
    op.drop_column("search_profile", "conditions")
