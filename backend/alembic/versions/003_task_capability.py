"""task capability field migration

Revision ID: 003
Revises: 002
Create Date: 2026-06-02 19:10:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('tasks', sa.Column('required_capability', sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column('tasks', 'required_capability')
