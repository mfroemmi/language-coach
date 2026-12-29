"""Description of vocabulary entries."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("vocabulary", sa.Column("description", sa.Text, nullable=False, server_default=""))


def downgrade():
    op.drop_column("vocabulary", "description")
