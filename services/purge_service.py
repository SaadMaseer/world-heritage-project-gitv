from datetime import datetime, timedelta, timezone

from models.database import db, Subscription, NotificationLog


def _utc_now():
    return datetime.now(timezone.utc)


def _make_naive(dt):
    # SQLite often returns naive datetime values.
    # this keeps comparisons safe.
    if dt is None:
        return None

    if dt.tzinfo is not None:
        return dt.replace(tzinfo=None)

    return dt


def find_purge_candidates(days_old=365):
    cutoff = (_utc_now() - timedelta(days=days_old)).replace(tzinfo=None)

    subscriptions = Subscription.query.all()
    candidates = []

    for subscription in subscriptions:
        cancelled_at = _make_naive(subscription.cancelled_at)
        expires_at = _make_naive(subscription.expires_at)

        is_cancelled_old = (
            subscription.active is False
            and cancelled_at is not None
            and cancelled_at <= cutoff
        )

        is_expired_old = (
            subscription.active is False
            and expires_at is not None
            and expires_at <= cutoff
        )

        if is_cancelled_old or is_expired_old:
            candidates.append(subscription)

    return candidates


def preview_purge(days_old=365):
    candidates = find_purge_candidates(days_old)

    return {
        "success": True,
        "days_old": days_old,
        "count": len(candidates),
        "subscriptions": [subscription.to_dict() for subscription in candidates],
    }


def purge_old_cancelled_or_expired_subscriptions(days_old=365):
    candidates = find_purge_candidates(days_old)

    deleted = []

    for subscription in candidates:
        NotificationLog.query.filter_by(subscription_id=subscription.id).delete()

        deleted.append({
            "id": subscription.id,
            "email": subscription.email,
            "phone": subscription.phone,
            "cancelled_at": subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
            "expires_at": subscription.expires_at.isoformat() if subscription.expires_at else None,
        })

        db.session.delete(subscription)

    db.session.commit()

    return {
        "success": True,
        "days_old": days_old,
        "deleted_count": len(deleted),
        "deleted": deleted,
    }