"""agent run retry count migration

Revision ID: 007
Revises: 006
Create Date: 2026-06-02 20:05:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('agent_runs', sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'))


def downgrade() -> None:
    op.drop_column('agent_runs', 'retry_count')
