"""create rooms and room players

Revision ID: 7c3e9a41d5b2
Revises: 01d5ca582b08
Create Date: 2026-12-26 22:30:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '7c3e9a41d5b2'
down_revision: str | Sequence[str] | None = '01d5ca582b08'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('rooms',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('code', sa.String(length=6), nullable=False),
    sa.Column('host_id', sa.BigInteger(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('max_players', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['host_id'], ['users.id'], name=op.f('fk_rooms_host_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rooms')),
    sa.UniqueConstraint('code', name=op.f('uq_rooms_code')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci'
    )
    op.create_index(op.f('ix_rooms_host_id'), 'rooms', ['host_id'], unique=False)
    op.create_table('room_players',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('room_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('display_name', sa.String(length=32), nullable=False),
    sa.Column('is_host', sa.Boolean(), nullable=False),
    sa.Column('joined_at', sa.DateTime(), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], name=op.f('fk_room_players_room_id_rooms')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_room_players_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_room_players')),
    sa.UniqueConstraint('room_id', 'user_id', name=op.f('uq_room_players_room_id')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci'
    )
    op.create_index(op.f('ix_room_players_user_id'), 'room_players', ['user_id'], unique=False)


def downgrade() -> None:
    # No drop_index: MySQL refuses to drop an index backing a foreign key, and
    # dropping the table removes it anyway.
    op.drop_table('room_players')
    op.drop_table('rooms')
