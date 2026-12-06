"""Add payment idempotency and callback event history."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4a8c7d1e2f3"
down_revision: Union[str, None] = "8e2b4e0a1f7c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.create_index(
        op.f("ix_transactions_idempotency_key"),
        "transactions",
        ["idempotency_key"],
        unique=True,
    )
    op.create_table(
        "payment_callback_events",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("transaction_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("checkout_request_id", sa.String(length=100), nullable=False),
        sa.Column("event_key", sa.String(length=64), nullable=False),
        sa.Column("result_code", sa.Integer(), nullable=False),
        sa.Column("result_description", sa.Text(), nullable=True),
        sa.Column("mpesa_receipt_number", sa.String(length=50), nullable=True),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["transaction_id"], ["transactions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_key"),
    )
    op.create_index(
        op.f("ix_payment_callback_events_transaction_id"),
        "payment_callback_events",
        ["transaction_id"],
        unique=False,
    )
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("transactions") as batch_op:
            batch_op.create_unique_constraint(
                "uq_transactions_mpesa_receipt_number",
                ["mpesa_receipt_number"],
            )
    else:
        op.create_unique_constraint(
            "uq_transactions_mpesa_receipt_number",
            "transactions",
            ["mpesa_receipt_number"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("transactions") as batch_op:
            batch_op.drop_constraint(
                "uq_transactions_mpesa_receipt_number",
                type_="unique",
            )
    else:
        op.drop_constraint(
            "uq_transactions_mpesa_receipt_number",
            "transactions",
            type_="unique",
        )
    op.drop_index(
        op.f("ix_payment_callback_events_transaction_id"),
        table_name="payment_callback_events",
    )
    op.drop_table("payment_callback_events")
    op.drop_index(op.f("ix_transactions_idempotency_key"), table_name="transactions")
    op.drop_column("transactions", "idempotency_key")
