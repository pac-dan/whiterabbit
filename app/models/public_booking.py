from app import db
from datetime import datetime
from app.utils.clock import utc_now


class PublicBooking(db.Model):
    """
    Booking/order record for the public flow:
    Packages -> Stripe -> Waiver -> Calendly

    This intentionally does NOT depend on user login.
    """

    __tablename__ = 'public_bookings'

    id = db.Column(db.Integer, primary_key=True)

    # Customer info (collected at waiver step)
    customer_email = db.Column(db.String(200), nullable=True, index=True)
    customer_name = db.Column(db.String(200), nullable=True)

    # Package info (from our PACKAGES dict + Stripe metadata)
    package_key = db.Column(db.String(50), nullable=False, index=True)
    package_name = db.Column(db.String(200), nullable=False)

    # Money (Stripe uses cents)
    amount_cents = db.Column(db.Integer, nullable=False, default=0)
    currency = db.Column(db.String(10), nullable=False, default='eur')

    # Stripe identifiers
    stripe_checkout_session_id = db.Column(db.String(255), nullable=True, unique=True, index=True)
    stripe_payment_intent_id = db.Column(db.String(255), nullable=True, index=True)
    paid_at = db.Column(db.DateTime, nullable=True)

    # Half up front (9 Dec 2026): amount_cents is what the checkout charged (the
    # deposit). price_cents is the full price; empty on orders paid in full.
    price_cents = db.Column(db.Integer, nullable=True)
    balance_checkout_session_id = db.Column(db.String(255), nullable=True, index=True)
    balance_paid_at = db.Column(db.DateTime, nullable=True)
    balance_method = db.Column(db.String(10), nullable=True)  # card or cash

    # Waiver linkage (latest waiver id for convenience)
    latest_waiver_id = db.Column(db.Integer, nullable=True, index=True)

    # Calendly linkage (best-effort; may be empty if Calendly doesn't return details)
    calendly_invitee_uuid = db.Column(db.String(100), nullable=True, index=True)
    calendly_event_uuid = db.Column(db.String(100), nullable=True, index=True)
    calendly_event_start = db.Column(db.DateTime, nullable=True)
    calendly_timezone = db.Column(db.String(100), nullable=True)
    calendly_location = db.Column(db.String(255), nullable=True)

    # Date form answers (GAPS.md G-04). Asked for, never a confirmed day.
    first_choice_date = db.Column(db.Date, nullable=True)
    second_choice_date = db.Column(db.Date, nullable=True)
    riders = db.Column(db.Integer, nullable=True)
    riding_level = db.Column(db.String(60), nullable=True)
    contact_phone = db.Column(db.String(30), nullable=True)
    rider_notes = db.Column(db.Text, nullable=True)
    date_requested_at = db.Column(db.DateTime, nullable=True)

    # Permission to post (GAPS.md G-08): yes or no, and when. Never yes by default.
    may_post = db.Column(db.Boolean, nullable=True)
    may_post_at = db.Column(db.DateTime, nullable=True)

    # Booking emails (GAPS.md G-09): when each was sent; empty means not sent yet.
    guest_email_sent_at = db.Column(db.DateTime, nullable=True)
    staff_email_sent_at = db.Column(db.DateTime, nullable=True)

    # Status in this public flow
    status = db.Column(db.String(40), nullable=False, default='paid', index=True)
    # paid -> waiver_signed -> date_requested -> scheduled -> completed/cancelled (admin-managed after that)

    # Admin-managed fields
    admin_notes = db.Column(db.Text, nullable=True)
    video_links = db.Column(db.Text, nullable=True)  # JSON/text of links
    delivered_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    @property
    def full_price_cents(self):
        return self.price_cents or self.amount_cents

    @property
    def balance_cents(self):
        return max(0, self.full_price_cents - self.amount_cents)

    @property
    def balance_due(self):
        """True while the second half is still owed."""
        return self.balance_cents > 0 and not self.balance_paid_at

    def __repr__(self):
        return f"<PublicBooking {self.id} {self.package_key} {self.status}>"


