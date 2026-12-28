"""Corrections and vocabulary."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "corrections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("message_id", sa.Integer, sa.ForeignKey("messages.id"), nullable=False, unique=True),
        sa.Column("corrected_text", sa.Text, nullable=False),
        sa.Column("alternatives", sa.JSON, nullable=False),
        sa.Column("positives", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "correction_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("correction_id", sa.Integer, sa.ForeignKey("corrections.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("original", sa.Text, nullable=False),
        sa.Column("corrected", sa.Text, nullable=False),
        sa.Column("explanation", sa.Text, nullable=False),
        sa.Column("rule", sa.Text, nullable=False),
    )
    op.create_index("ix_correction_items_correction_id", "correction_items", ["correction_id"])
    op.create_index("ix_correction_items_category", "correction_items", ["category"])
    op.create_table(
        "vocabulary",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("english", sa.String(200), nullable=False),
        sa.Column("english_key", sa.String(200), nullable=False, unique=True),
        sa.Column("german", sa.String(200), nullable=False),
        sa.Column("example", sa.Text, nullable=False),
        sa.Column("word_type", sa.String(20), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("message_id", sa.Integer, sa.ForeignKey("messages.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stage", sa.Integer, nullable=False),
        sa.Column("review_count", sa.Integer, nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_vocabulary_message_id", "vocabulary", ["message_id"])
    op.create_index("ix_vocabulary_due_at", "vocabulary", ["due_at"])
    op.create_table(
        "vocabulary_reviews",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("vocabulary_id", sa.Integer, sa.ForeignKey("vocabulary.id"), nullable=False),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("stage", sa.Integer, nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_vocabulary_reviews_vocabulary_id", "vocabulary_reviews", ["vocabulary_id"])


def downgrade():
    for table in ("vocabulary_reviews", "vocabulary", "correction_items", "corrections"):
        op.drop_table(table)
