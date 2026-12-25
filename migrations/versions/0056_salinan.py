"""Catatan perubahan untuk salinan PadiFlow, kursor, dan perintah masuk.

Hanya menambah tabel dan pemicu; tak satu pun baris yang ada diubah. Selama
basis datanya masih satu, catatannya terisi tetapi tak ada yang disalin.
"""
from alembic import op
import sqlalchemy as sa

from app.timbangan.salinan import inti
from app.timbangan.salinan.aturan import AWALAN, KIRIM

revision = '0056_salinan'
down_revision = '0055_pemakaian_padiflow'
branch_labels = depends_on = None


def upgrade():
    op.create_table('timbangan_perintah',
        sa.Column('kunci', sa.String(64), primary_key=True),
        sa.Column('jenis', sa.String(20), nullable=False),
        sa.Column('waktu', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        # SQLite hanya dipakai uji skema; tanpa pemicu, tak ada yang disalin.
        from app.timbangan.salinan.models import PerubahanSalinan, SumberSalinan
        for model in (PerubahanSalinan, SumberSalinan):
            model.__table__.create(bind)
        return
    for sql in inti.sql_skema(AWALAN):
        op.execute(sa.text(sql.replace(':', r'\:')))
    op.execute(sa.text(inti.sql_fungsi(AWALAN, bind.scalar(sa.text('SELECT current_schema()'))).replace(':', r'\:')))
    # Dikunci dulu, baru disalin; lihat 0053.
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Sebagian tabel milik migrasi PadiFlow; pemasangan mandiri boleh belum punya.
    ada = [t for t in KIRIM.values() if bind.scalar(sa.text('SELECT to_regclass(:t) IS NOT NULL'), {'t': t.nama})]
    op.execute(f"LOCK TABLE {', '.join(t.nama for t in ada)} IN SHARE ROW EXCLUSIVE MODE")
    for t in ada:
        for sql in inti.sql_pasang(AWALAN, t):
            op.execute(sa.text(sql.replace(':', r'\:')))


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        for t in KIRIM.values():
            if bind.scalar(sa.text('SELECT to_regclass(:t) IS NOT NULL'), {'t': t.nama}):
                op.execute(f'DROP TRIGGER IF EXISTS {AWALAN}salinan_catat ON {t.nama}')
        op.execute(f'DROP FUNCTION IF EXISTS {AWALAN}salinan_catat()')
        op.drop_table(f'{AWALAN}salinan_sumber')
        op.drop_table(f'{AWALAN}salinan_perubahan')
    op.drop_table('timbangan_perintah')
