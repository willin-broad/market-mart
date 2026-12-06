"""Add buyer ownership to transactions."""

from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


revision: str = "8e2b4e0a1f7c"
down_revision: Union[str, None] = "d6dbd04eb9c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    buyer_type = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        inspector = sa.inspect(bind)
        transaction_columns = {
            column["name"] for column in inspector.get_columns("transactions")
        }
        with op.batch_alter_table("transactions") as batch_op:
            if "buyer_id" not in transaction_columns:
                batch_op.add_column(
                    sa.Column("buyer_id", buyer_type, nullable=True)
                )
            batch_op.create_foreign_key(
                "fk_transactions_buyer_id_users",
                "users",
                ["buyer_id"],
                ["id"],
                ondelete="CASCADE",
            )
        return

    if context.is_offline_mode():
        op.add_column("transactions", sa.Column("buyer_id", buyer_type, nullable=True))
        op.create_foreign_key(
            "fk_transactions_buyer_id_users",
            "transactions",
            "users",
            ["buyer_id"],
            ["id"],
            ondelete="CASCADE",
        )
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)

    transaction_columns = {column["name"]: column for column in inspector.get_columns("transactions")}
    if "buyer_id" not in transaction_columns:
        op.add_column("transactions", sa.Column("buyer_id", buyer_type, nullable=True))
    elif bind.dialect.name != "sqlite":
        op.alter_column(
            "transactions",
            "buyer_id",
            existing_type=transaction_columns["buyer_id"]["type"],
            type_=buyer_type,
            existing_nullable=True,
        )

    foreign_keys = inspector.get_foreign_keys("transactions")
    if not any(foreign_key.get("name") == "fk_transactions_buyer_id_users" for foreign_key in foreign_keys):
        op.create_foreign_key(
            "fk_transactions_buyer_id_users",
            "transactions",
            "users",
            ["buyer_id"],
            ["id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        inspector = sa.inspect(bind)
        foreign_keys = inspector.get_foreign_keys("transactions")
        with op.batch_alter_table("transactions") as batch_op:
            if any(
                foreign_key.get("name") == "fk_transactions_buyer_id_users"
                for foreign_key in foreign_keys
            ):
                batch_op.drop_constraint(
                    "fk_transactions_buyer_id_users",
                    type_="foreignkey",
                )
            if any(
                column["name"] == "buyer_id"
                for column in inspector.get_columns("transactions")
            ):
                batch_op.drop_column("buyer_id")
        return

    inspector = sa.inspect(bind)
    foreign_keys = inspector.get_foreign_keys("transactions")
    if any(foreign_key.get("name") == "fk_transactions_buyer_id_users" for foreign_key in foreign_keys):
        op.drop_constraint("fk_transactions_buyer_id_users", "transactions", type_="foreignkey")
    if any(column["name"] == "buyer_id" for column in inspector.get_columns("transactions")):
        op.drop_column("transactions", "buyer_id")