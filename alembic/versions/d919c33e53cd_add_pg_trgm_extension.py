"""add pg_trgm extension

Revision ID: d919c33e53cd
Revises: b4860187dfb9
Create Date: 2026-03-05 15:44:15.611462

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd919c33e53cd'
down_revision: Union[str, None] = 'b4860187dfb9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ДОДАНО: Вмикаємо розширення pg_trgm
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

def downgrade() -> None:
    # ДОДАНО: Вимикаємо розширення при відкаті
    op.execute("DROP EXTENSION IF EXISTS pg_trgm;")