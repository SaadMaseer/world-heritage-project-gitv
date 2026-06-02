from flask import Blueprint, send_from_directory


frontend_bp = Blueprint("frontend", __name__)


@frontend_bp.get("/")
def home():
    return send_from_directory("frontend", "index.html")


@frontend_bp.get("/details")
def details():
    return send_from_directory("frontend", "details.html")


@frontend_bp.get("/payment-success")
def payment_success():
    return send_from_directory("frontend", "payment-success.html")


@frontend_bp.get("/payment")
def payment():
    return send_from_directory("frontend", "payment.html")


@frontend_bp.get("/account")
def account():
    return send_from_directory("frontend", "account.html")


@frontend_bp.get("/payment-cancelled")
def payment_cancelled():
    return """
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <title>Payment cancelled</title>
        <link rel="stylesheet" href="/css/styles.css">
    </head>
    <body>
        <main class="page-box">
            <h1>Payment cancelled</h1>
            <p>The payment was cancelled. No subscription was activated.</p>
            <a class="button-link" href="/">Try again</a>
        </main>
    </body>
    </html>
    """
