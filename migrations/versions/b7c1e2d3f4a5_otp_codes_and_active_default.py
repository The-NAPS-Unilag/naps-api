"""store OTPs in the database; default is_active to true

Revision ID: b7c1e2d3f4a5
Revises: 3b618ef4319d
Create Date: 2026-12-09 09:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = 'b7c1e2d3f4a5'
down_revision = '3b618ef4319d'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'otp_codes',
        sa.Column('email', sa.String(length=120), nullable=False),
        sa.Column('hashed_otp', sa.String(length=256), nullable=False),
        sa.Column('purpose', sa.String(length=32), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('request_count', sa.Integer(), nullable=False),
        sa.Column('first_request_time', sa.DateTime(), nullable=False),
        sa.Column('last_request_time', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('email'),
    )
    # is_active was added without a default, so older rows are NULL.
    op.execute('UPDATE "user" SET is_active = TRUE WHERE is_active IS NULL')


def downgrade():
    op.drop_table('otp_codes')
