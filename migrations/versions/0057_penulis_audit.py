"""Siapa yang menyimpan barisnya: Rust atau Python. Hanya menambah kolom kosong."""
from alembic import op
import sqlalchemy as sa

revision = '0057_penulis_audit'
down_revision = '0056_salinan'
branch_labels = depends_on = None


def upgrade():
    op.add_column('timbangan_audit', sa.Column('penulis', sa.String(8)))


def downgrade():
    with op.batch_alter_table('timbangan_audit') as batch:
        batch.drop_column('penulis')
