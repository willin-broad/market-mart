import asyncio
import hashlib
import json
import logging
from datetime import datetime, timedelta

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models.notification import Notification, NotificationType
from app.models.payment import (
    EscrowStatus,
    PaymentReconciliationEvent,
    Product,
    SellerAccount,
    Transaction,
    TransactionStatus,
)
from app.services.email import send_password_reset_email
from app.services import mpesa as mpesa_svc

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.tasks.send_password_reset_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def send_password_reset_email_task(self, to: str, reset_url: str) -> str:
    send_password_reset_email(to, reset_url)
    return "sent"


@celery_app.task(
    bind=True,
    name="app.tasks.create_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def create_notification_task(
    self,
    user_id: int,
    notification_type: str,
    title: str,
    body: str,
    link: str | None = None,
    deduplication_key: str | None = None,
) -> str:
    with SessionLocal() as db:
        notification = Notification(
            user_id=user_id,
            type=NotificationType(notification_type),
            title=title,
            body=body,
            link=link,
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return str(notification.id)


@celery_app.task(
    bind=True,
    name="app.tasks.reconcile_payment",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def reconcile_payment_task(self, transaction_id: int) -> dict:
    with SessionLocal() as db:
        txn = db.query(Transaction).filter(Transaction.id == transaction_id).with_for_update().first()
        if not txn:
            return {"transaction_id": transaction_id, "status": "not_found"}
        if txn.status != TransactionStatus.pending:
            return {"transaction_id": transaction_id, "status": txn.status.value}
        if not txn.transaction_id:
            return {"transaction_id": transaction_id, "status": "missing_checkout_id"}

        try:
            response = asyncio.run(mpesa_svc.query_stk_status(txn.transaction_id))
        except Exception as exc:
            logger.exception("M-Pesa reconciliation failed for transaction %s", transaction_id)
            raise exc

        payload = json.dumps(response, sort_keys=True, separators=(",", ":"))
        event_key = hashlib.sha256(
            f"{txn.transaction_id}:{payload}".encode()
        ).hexdigest()
        if db.query(PaymentReconciliationEvent).filter(
            PaymentReconciliationEvent.event_key == event_key
        ).first():
            return {"transaction_id": transaction_id, "status": "already_reconciled"}

        try:
            result_code = int(response.get("ResultCode", -1))
        except (TypeError, ValueError):
            result_code = None
        result_desc = response.get("ResultDesc") or response.get("ResponseDescription")

        db.add(PaymentReconciliationEvent(
            transaction_id=txn.id,
            checkout_request_id=txn.transaction_id,
            event_key=event_key,
            result_code=result_code,
            result_description=result_desc,
            response_payload=payload,
        ))

        if result_code == 0:
            txn.status = TransactionStatus.success
            txn.description = "Payment reconciled successfully"
            txn.escrow_status = EscrowStatus.held
            product = db.query(Product).filter(Product.id == txn.product_id).first()
            if product:
                db.add_all([
                    Notification(
                        user_id=product.user_id,
                        type=NotificationType.payment_received,
                        title="Payment received",
                        body=f"You received KES {txn.amount} for '{product.product_name}'.",
                        link="#/payments",
                    ),
                    Notification(
                        user_id=product.user_id,
                        type=NotificationType.listing_sold,
                        title="Listing sold!",
                        body=f"Your listing '{product.product_name}' has been purchased.",
                        link="#/analytics/seller",
                    ),
                ])
        elif result_code == 1032:
            txn.status = TransactionStatus.cancelled
            txn.description = "Cancelled and reconciled"
        elif result_code is not None and result_code >= 0:
            txn.status = TransactionStatus.failed
            txn.description = result_desc or "Payment failed and reconciled"

        db.commit()
        return {"transaction_id": transaction_id, "status": txn.status.value}


@celery_app.task(name="app.tasks.reconcile_pending_payments")
def reconcile_pending_payments() -> dict:
    cutoff = datetime.utcnow() - timedelta(minutes=5)
    with SessionLocal() as db:
        pending = db.query(Transaction).filter(
            Transaction.status == TransactionStatus.pending,
            Transaction.transaction_id.is_not(None),
            Transaction.date_created <= cutoff,
        ).order_by(Transaction.date_created.asc()).limit(100).all()
        transaction_ids = [txn.id for txn in pending]

    for transaction_id in transaction_ids:
        reconcile_payment_task.apply_async(
            args=[transaction_id],
            task_id=f"reconcile-payment-{transaction_id}",
        )
    return {"scheduled": len(transaction_ids)}
