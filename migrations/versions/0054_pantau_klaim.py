"""Asal klaim dan catatan selisih dua penjaga tiket. Tidak mengubah tiket."""
from alembic import op
import sqlalchemy as sa

revision = '0054_pantau_klaim'
down_revision = '0053_versi_klaim_tiket'
branch_labels = depends_on = None


def upgrade():
    op.add_column('timbangan_klaim', sa.Column('asal', sa.String(12), nullable=False, server_default='padiflow'))
    op.create_table('timbangan_klaim_selisih',
        sa.Column('transaksi_id', sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column('tindakan', sa.String(24), primary_key=True),
        sa.Column('lama', sa.Boolean(), nullable=False),
        sa.Column('baru', sa.Boolean(), nullable=False),
        sa.Column('sebab', sa.String(40), nullable=False),
        sa.Column('rincian', sa.Text()),
        sa.Column('aktif', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('pertama', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('terakhir', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))


def downgrade():
    op.drop_table('timbangan_klaim_selisih')
    # Klaim pantauan bisa disalin ulang kapan saja; yang diajukan PadiFlow tidak.
    op.execute("DELETE FROM timbangan_klaim WHERE asal = 'pantau'")
    with op.batch_alter_table('timbangan_klaim') as batch:
        batch.drop_column('asal')
