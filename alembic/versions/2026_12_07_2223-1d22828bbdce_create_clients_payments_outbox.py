"""create clients payments outbox.

Revision ID: 1d22828bbdce
Revises:
Create Date: 2026-12-07 22:23:49.961704

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = '1d22828bbdce'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'clients',
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('api_key_hash', sa.String(length=64), nullable=False),
        sa.Column('api_key_prefix', sa.String(length=12), nullable=False),
        sa.Column(
            'is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False
        ),
        sa.Column(
            'id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('clients_pkey')),
        sa.UniqueConstraint('api_key_hash', name=op.f('clients_api_key_hash_key')),
    )
    op.create_table(
        'outbox',
        sa.Column('event_type', sa.String(length=128), nullable=False),
        sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            'id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('outbox_pkey')),
    )
    op.create_index(
        'outbox_unpublished_idx',
        'outbox',
        ['created_at'],
        unique=False,
        postgresql_where=sa.text('published_at IS NULL'),
    )
    op.create_table(
        'payments',
        sa.Column('client_id', sa.UUID(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column(
            'currency',
            sa.Enum(
                'RUB',
                'USD',
                'EUR',
                name='currency',
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column(
            'metadata',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default='{}',
            nullable=False,
        ),
        sa.Column(
            'status',
            sa.Enum(
                'pending',
                'succeeded',
                'failed',
                name='status',
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            server_default='pending',
            nullable=False,
        ),
        sa.Column('idempotency_key', sa.String(length=255), nullable=False),
        sa.Column('request_hash', sa.String(length=64), nullable=False),
        sa.Column('webhook_url', sa.String(length=2048), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            'id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint('amount > 0', name=op.f('payments_amount_positive_check')),
        sa.ForeignKeyConstraint(
            ['client_id'], ['clients.id'], name=op.f('payments_client_id_fkey')
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('payments_pkey')),
        sa.UniqueConstraint(
            'client_id', 'idempotency_key', name='payments_client_id_idempotency_key_key'
        ),
    )
    op.create_index('payments_status_idx', 'payments', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index('payments_status_idx', table_name='payments')
    op.drop_table('payments')
    op.drop_index(
        'outbox_unpublished_idx',
        table_name='outbox',
        postgresql_where=sa.text('published_at IS NULL'),
    )
    op.drop_table('outbox')
    op.drop_table('clients')
