"""Additive immutable source-cycle binding and correction outbox; no backfill."""
from alembic import op
import sqlalchemy as sa
revision='0052_siklus_pengiriman'
down_revision='0051_pengiriman_pk'
branch_labels=depends_on=None

def upgrade():
    op.create_table('timbangan_siklus_pengiriman',
        sa.Column('company_id',sa.Integer(),primary_key=True),
        sa.Column('siklus_id',sa.String(36),primary_key=True),
        sa.Column('transaksi_id',sa.Integer(),sa.ForeignKey('timbangan_transaksi.id'),unique=True),
        sa.Column('sidik_awal',sa.String(64),nullable=False),
        sa.Column('identitas_sumber',sa.JSON(),nullable=False),
        sa.Column('akun_id',sa.Integer(),sa.ForeignKey('timbangan_akun.id'),nullable=False),
        sa.CheckConstraint('company_id > 0',name='ck_timbangan_siklus_company'))
    op.create_table('timbangan_koreksi_siklus',
        sa.Column('kunci',sa.String(36),primary_key=True),
        sa.Column('company_id',sa.Integer(),nullable=False),
        sa.Column('siklus_id',sa.String(36),nullable=False),
        sa.Column('transaksi_id',sa.Integer(),sa.ForeignKey('timbangan_transaksi.id'),nullable=False),
        sa.Column('akun_id',sa.Integer(),sa.ForeignKey('timbangan_akun.id'),nullable=False),
        sa.Column('sidik',sa.String(64),nullable=False),sa.Column('status',sa.String(24),nullable=False),
        sa.Column('permintaan',sa.JSON(),nullable=False),sa.Column('jawaban',sa.JSON(),nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['company_id','siklus_id'],['timbangan_siklus_pengiriman.company_id','timbangan_siklus_pengiriman.siklus_id'],name='fk_timbangan_koreksi_siklus_binding'),
        sa.CheckConstraint("status IN ('preparing','pending','confirmed')",name='ck_timbangan_koreksi_siklus_status'))
    op.create_index('ix_timbangan_koreksi_siklus_transaksi_id','timbangan_koreksi_siklus',['transaksi_id'])

def downgrade():
    for name in ('timbangan_koreksi_siklus','timbangan_siklus_pengiriman'):
        if op.get_bind().execute(sa.text('SELECT 1 FROM '+name+' LIMIT 1')).first():
            raise RuntimeError('Binding/receipt siklus sudah dipakai; jangan hapus identitas atau audit saat rollback.')
    op.drop_table('timbangan_koreksi_siklus');op.drop_table('timbangan_siklus_pengiriman')
