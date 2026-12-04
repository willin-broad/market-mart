"""Trust & Safety router — content reporting and profanity filtering."""
import logging
import re
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.safety import AuditLog, BannedWord, Report, ReportStatus, ReportTargetType
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/reports", tags=["safety"])

PAGE_SIZE = 30

# Built-in basic profanity list — extend via /api/admin/banned-words
_DEFAULT_BANNED = {"spam", "scam", "fraud", "fake", "cheat", "phishing"}
_banned_cache: set[str] = set(_DEFAULT_BANNED)


def load_banned_words(db: Session) -> set[str]:
    """Load DB banned words merged with defaults. Called lazily."""
    rows = db.query(BannedWord.word).all()
    return _DEFAULT_BANNED | {r[0].lower() for r in rows}


def check_profanity(text: str, db: Session) -> Optional[str]:
    """Return the first banned word found, or None if clean."""
    words = load_banned_words(db)
    lower = text.lower()
    for w in words:
        if re.search(rf"\b{re.escape(w)}\b", lower):
            return w
    return None


@router.post("/", status_code=201)
async def submit_report(
    target_type: str = Form(..., description="user, product, or post"),
    target_id: int = Form(...),
    reason: str = Form(..., max_length=500),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    try:
        ttype = ReportTargetType(target_type)
    except ValueError:
        raise HTTPException(400, "target_type must be user, product, or post")

    report = Report(
        reporter_id=current_user.id,
        target_type=ttype,
        target_id=target_id,
        reason=reason,
        status=ReportStatus.pending,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    logger.info("Report %s filed by user %s against %s %s", report.id, current_user.id, target_type, target_id)
    return {"id": report.id, "message": "Report submitted. Our team will review it shortly."}


@router.get("/")
async def list_reports(
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Admin only: list all reports."""
    if not current_user.is_admin:
        raise HTTPException(403, "Admin access required")
    query = db.query(Report)
    if status:
        query = query.filter(Report.status == status)
    total = query.count()
    reports = query.order_by(Report.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "reports": [
            {
                "id": r.id,
                "reporter_id": r.reporter_id,
                "target_type": r.target_type.value,
                "target_id": r.target_id,
                "reason": r.reason,
                "status": r.status.value,
                "admin_note": r.admin_note,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.patch("/{report_id}")
async def update_report(
    report_id: int,
    status: str = Form(...),
    admin_note: Optional[str] = Form(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Admin only: update report status and add note."""
    if not current_user.is_admin:
        raise HTTPException(403, "Admin access required")
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(404, "Report not found")
    try:
        report.status = ReportStatus(status)
    except ValueError:
        raise HTTPException(400, "Invalid status")
    report.admin_note = admin_note
    report.reviewed_at = datetime.utcnow()
    db.commit()

    # Audit log
    db.add(AuditLog(
        admin_id=current_user.id,
        action="review_report",
        target_type="report",
        target_id=report_id,
        reason=admin_note,
    ))
    db.commit()
    return {"message": "Report updated"}
