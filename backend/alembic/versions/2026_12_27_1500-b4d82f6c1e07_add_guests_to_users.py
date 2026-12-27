"""add guests to users

Revision ID: b4d82f6c1e07
Revises: 7c3e9a41d5b2
Create Date: 2026-12-27 15:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b4d82f6c1e07'
down_revision: str | Sequence[str] | None = '7c3e9a41d5b2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The server default makes every existing row a registered user.
    op.add_column('users', sa.Column('is_guest', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column('users', sa.Column('guest_room_id', sa.BigInteger(), nullable=True))
    op.alter_column('users', 'email', existing_type=sa.String(length=254), nullable=True)
    op.alter_column('users', 'password_hash', existing_type=sa.String(length=255), nullable=True)
    op.create_index(op.f('ix_users_guest_room_id'), 'users', ['guest_room_id'], unique=False)
    op.create_foreign_key(op.f('fk_users_guest_room_id_rooms'), 'users', 'rooms', ['guest_room_id'], ['id'])
    op.create_check_constraint(
        op.f('ck_users_guest_fields'),
        'users',
        '(is_guest AND guest_room_id IS NOT NULL AND email IS NULL AND password_hash IS NULL)'
        ' OR (NOT is_guest AND guest_room_id IS NULL AND email IS NOT NULL AND password_hash IS NOT NULL)',
    )


def downgrade() -> None:
    # NOT NULL comes first: if guests exist, MySQL refuses it here, before anything has
    # changed. Remove the guests by hand if the downgrade is really wanted.
    op.alter_column('users', 'email', existing_type=sa.String(length=254), nullable=False)
    op.alter_column('users', 'password_hash', existing_type=sa.String(length=255), nullable=False)
    op.drop_constraint(op.f('ck_users_guest_fields'), 'users', type_='check')
    op.drop_constraint(op.f('fk_users_guest_room_id_rooms'), 'users', type_='foreignkey')
    op.drop_index(op.f('ix_users_guest_room_id'), table_name='users')
    op.drop_column('users', 'guest_room_id')
    op.drop_column('users', 'is_guest')
