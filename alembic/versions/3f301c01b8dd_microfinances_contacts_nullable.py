"""microfinances: contacts nullable

Revision ID: 3f301c01b8dd
Revises: c7a8b017bb3b
Create Date: 2025-09-14 03:58:30.413663

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa  # noqa: F401

# revision identifiers, used by Alembic.
revision: str = '3f301c01b8dd'
down_revision: Union[str, None] = 'c7a8b017bb3b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    pass

def downgrade() -> None:
    pass
