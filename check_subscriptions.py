from app import create_app
from models.database import Subscription


app = create_app()

with app.app_context():
    subscriptions = Subscription.query.order_by(Subscription.id.asc()).all()

    if not subscriptions:
        print("No subscriptions found in the database.")
    else:
        print(f"Found {len(subscriptions)} subscription(s):")
        print("-" * 60)

        for subscription in subscriptions:
            print(f"ID: {subscription.id}")
            print(f"Email: {subscription.email}")
            print(f"Phone: {subscription.phone}")
            print(f"Active: {subscription.active}")
            print(f"Stripe status: {subscription.stripe_payment_status}")
            print(f"Muted sites: {subscription.muted_site_ids}")
            print("-" * 60)