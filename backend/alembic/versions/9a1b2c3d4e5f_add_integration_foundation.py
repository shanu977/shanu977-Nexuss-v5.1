"""Add shared Nexuss Lab integration foundation tables.

Revision ID: 9a1b2c3d4e5f
Revises: a7c1e9d2f3b4
Create Date: 2026-11-28 00:00:00.000000

Adds storage for the single shared Tool Registry execution lifecycle:

* integration_connections — future OAuth connection metadata and encrypted
  token storage (Phase A prepares the table; no provider flow writes to it).
* integration_executions — one execution/approval/history record shared by
  Native API Plugins and MCP-discovered tools.

No raw tokens, API keys, message bodies or file contents are stored. Validated
tool input is Fernet-encrypted before being persisted. Idempotent: objects are
created only when absent, because startup also runs Base.metadata.create_all.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "9a1b2c3d4e5f"
down_revision: Union[str, None] = "a7c1e9d2f3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables() -> set:
    bind = op.get_bind()
    return set(sa.inspect(bind).get_table_names())


def _existing_indexes(table: str) -> set:
    bind = op.get_bind()
    return {i["name"] for i in sa.inspect(bind).get_indexes(table)}


def _create_missing_indexes(table: str, wanted: dict[str, tuple[list[str], bool]]) -> None:
    existing = _existing_indexes(table)
    for name, (columns, unique) in wanted.items():
        if name not in existing:
            op.create_index(name, table, columns, unique=unique)


def upgrade() -> None:
    tables = _existing_tables()

    if "integration_connections" not in tables:
        op.create_table(
            "integration_connections",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("user_id", sa.String(), nullable=False),
            sa.Column(
                "workspace_id",
                sa.String(),
                nullable=False,
                server_default="default",
            ),
            sa.Column("provider", sa.String(), nullable=False),
            sa.Column(
                "method", sa.String(), nullable=False, server_default="native_api"
            ),
            sa.Column(
                "status", sa.String(), nullable=False, server_default="disconnected"
            ),
            sa.Column("encrypted_access_token", sa.Text(), nullable=True),
            sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
            sa.Column("token_expires_at", sa.BigInteger(), nullable=True),
            sa.Column("scopes", sa.Text(), nullable=True),
            sa.Column("account_identifier", sa.String(), nullable=True),
            sa.Column("created_at", sa.BigInteger(), nullable=False),
            sa.Column("updated_at", sa.BigInteger(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id",
                "provider",
                "workspace_id",
                name="uq_integration_connection_owner",
            ),
        )
        _create_missing_indexes(
            "integration_connections",
            {
                "ix_integration_connections_user_id": (["user_id"], False),
                "ix_integration_connections_workspace_id": (["workspace_id"], False),
                "ix_integration_connections_provider": (["provider"], False),
                "ix_integration_connections_status": (["status"], False),
                "ix_integration_connections_updated_at": (["updated_at"], False),
            },
        )

    if "integration_executions" not in tables:
        op.create_table(
            "integration_executions",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("user_id", sa.String(), nullable=True),
            sa.Column(
                "workspace_id",
                sa.String(),
                nullable=False,
                server_default="default",
            ),
            sa.Column("provider", sa.String(), nullable=False),
            sa.Column("tool_id", sa.String(), nullable=False),
            sa.Column(
                "method", sa.String(), nullable=False, server_default="native_api"
            ),
            sa.Column("status", sa.String(), nullable=False, server_default="pending"),
            sa.Column(
                "approval_status",
                sa.String(),
                nullable=False,
                server_default="not_required",
            ),
            sa.Column("idempotency_key", sa.String(), nullable=True),
            sa.Column("input_metadata", sa.Text(), nullable=True),
            sa.Column("encrypted_input", sa.Text(), nullable=True),
            sa.Column("output_metadata", sa.Text(), nullable=True),
            sa.Column("error_code", sa.String(), nullable=True),
            sa.Column("error_detail", sa.String(), nullable=True),
            sa.Column("approved_by", sa.String(), nullable=True),
            sa.Column("approved_at", sa.BigInteger(), nullable=True),
            sa.Column("created_at", sa.BigInteger(), nullable=False),
            sa.Column("updated_at", sa.BigInteger(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id",
                "workspace_id",
                "idempotency_key",
                name="uq_integration_exec_idem",
            ),
        )
        _create_missing_indexes(
            "integration_executions",
            {
                "ix_integration_executions_user_id": (["user_id"], False),
                "ix_integration_executions_workspace_id": (["workspace_id"], False),
                "ix_integration_executions_provider": (["provider"], False),
                "ix_integration_executions_tool_id": (["tool_id"], False),
                "ix_integration_executions_status": (["status"], False),
                "ix_integration_executions_approval_status": (
                    ["approval_status"],
                    False,
                ),
                "ix_integration_executions_idempotency_key": (
                    ["idempotency_key"],
                    False,
                ),
                "ix_integration_executions_created_at": (["created_at"], False),
            },
        )


def downgrade() -> None:
    tables = _existing_tables()
    if "integration_executions" in tables:
        op.drop_table("integration_executions")
    if "integration_connections" in tables:
        op.drop_table("integration_connections")
