import sqlite3
from pathlib import Path

from app import create_app
from models.database import db


def get_database_path():
    project_root = Path(__file__).resolve().parent

    possible_paths = [
        project_root / "instance" / "world_heritage.db",
        project_root / "world_heritage.db",
    ]

    for path in possible_paths:
        if path.exists():
            return path

    
    return project_root / "instance" / "world_heritage.db"


def get_existing_columns(cursor, table_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return {row[1] for row in cursor.fetchall()}


def add_column_if_missing(cursor, table_name, column_name, column_sql):
    existing_columns = get_existing_columns(cursor, table_name)

    if column_name not in existing_columns:
        print(f"Adding column: {table_name}.{column_name}")
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_sql}")
    else:
        print(f"Column already exists: {table_name}.{column_name}")


def create_unique_index_if_missing(cursor, index_name, table_name, column_name):
    cursor.execute(
        f"CREATE UNIQUE INDEX IF NOT EXISTS {index_name} "
        f"ON {table_name} ({column_name})"
    )
    print(f"Unique index is ready: {index_name}")


def main():
    app = create_app()

    with app.app_context():
        # this creates missing tables such as notification_logs.
        db.create_all()

    database_path = get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Using database: {database_path}")

    connection = sqlite3.connect(database_path)
    cursor = connection.cursor()

    add_column_if_missing(
        cursor,
        "subscriptions",
        "display_name",
        "display_name VARCHAR(120)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "bankid_identity_digest",
        "bankid_identity_digest VARCHAR(64)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "stripe_customer_id",
        "stripe_customer_id VARCHAR(255)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "stripe_payment_intent_id",
        "stripe_payment_intent_id VARCHAR(255)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "stripe_payment_idempotency_key",
        "stripe_payment_idempotency_key VARCHAR(255)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "stripe_payment_request_fingerprint",
        "stripe_payment_request_fingerprint VARCHAR(64)"
    )

    create_unique_index_if_missing(
        cursor,
        "ix_subscriptions_stripe_payment_intent_id",
        "subscriptions",
        "stripe_payment_intent_id"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "expires_at",
        "expires_at DATETIME"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "cancelled_at",
        "cancelled_at DATETIME"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "muted_site_ids",
        "muted_site_ids TEXT DEFAULT '' NOT NULL"
    )
    
    add_column_if_missing(
        cursor,
        "subscriptions",
        "selected_site_id",
        "selected_site_id VARCHAR(150)"
    )

    add_column_if_missing(
        cursor,
        "subscriptions",
        "visited_site_ids",
        "visited_site_ids TEXT DEFAULT '' NOT NULL"
    )

    connection.commit()
    connection.close()

    print("Database migration completed.")


if __name__ == "__main__":
    main()
