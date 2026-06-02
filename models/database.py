from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Subscription(db.Model):
    __tablename__ = "subscriptions"

    id = db.Column(db.Integer, primary_key=True)

    # only minimal contact data is stored for GDPR reasons.
    display_name = db.Column(db.String(120), nullable=True)
    email = db.Column(db.String(255), nullable=True, index=True)
    phone = db.Column(db.String(50), nullable=True, index=True)
    bankid_identity_digest = db.Column(db.String(64), nullable=True, index=True)

    active = db.Column(db.Boolean, default=False, nullable=False)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)

    stripe_payment_intent_id = db.Column(db.String(255), nullable=True, unique=True, index=True)
    stripe_payment_idempotency_key = db.Column(db.String(255), nullable=True)
    stripe_payment_request_fingerprint = db.Column(db.String(64), nullable=True)
    stripe_payment_status = db.Column(db.String(50), nullable=True)
    stripe_customer_id = db.Column(db.String(255), nullable=True)
    selected_site_id = db.Column(db.String(150), nullable=True, index=True)

    muted_site_ids = db.Column(db.Text, default="", nullable=False)
    visited_site_ids = db.Column(db.Text, default="", nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "display_name": self.display_name,
            "email": self.email,
            "phone": self.phone,
            "bankid_linked": bool(self.bankid_identity_digest),
            "active": self.active,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "stripe_payment_intent_id": self.stripe_payment_intent_id,
            "stripe_payment_status": self.stripe_payment_status,
            "stripe_customer_id": self.stripe_customer_id,
            "selected_site_id": self.selected_site_id,
            "muted_site_ids": self.muted_site_ids.split(",") if self.muted_site_ids else [],
            "visited_site_ids": self.visited_site_ids.split(",") if self.visited_site_ids else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            
        }


class NotificationLog(db.Model):
    __tablename__ = "notification_logs"

    id = db.Column(db.Integer, primary_key=True)

    subscription_id = db.Column(db.Integer, db.ForeignKey("subscriptions.id"), nullable=False)
    site_id = db.Column(db.String(100), nullable=False, index=True)

    channel = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(50), nullable=False)
    message = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    subscription = db.relationship("Subscription", backref="notification_logs")

    def to_dict(self):
        return {
            "id": self.id,
            "subscription_id": self.subscription_id,
            "site_id": self.site_id,
            "channel": self.channel,
            "status": self.status,
            "message": self.message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
