"""Rincian dan pelaku klaim, serta keadaan sambungan ke PadiFlow. Tidak mengubah tiket."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0055_pemakaian_padiflow'
down_revision = '0054_pantau_klaim'
branch_labels = depends_on = None


def upgrade():
    op.add_column('timbangan_klaim', sa.Column('rincian', sa.JSON().with_variant(JSONB(), 'postgresql')))
    op.add_column('timbangan_klaim', sa.Column('pelaku_id', sa.Integer()))
    op.add_column('timbangan_klaim', sa.Column('pelaku_nama', sa.String(120)))
    op.create_table('timbangan_sambungan',
        sa.Column('nama', sa.String(40), primary_key=True),
        sa.Column('nilai', sa.Text()),
        sa.Column('waktu', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))


def downgrade():
    op.drop_table('timbangan_sambungan')
    with op.batch_alter_table('timbangan_klaim') as batch:
        for nama in ('pelaku_nama', 'pelaku_id', 'rincian'):
            batch.drop_column(nama)
