from flask import Blueprint, jsonify, request

from bankid.bankid_service import (
    BankIdError,
    clear_bankid_verification,
    collect_authentication,
    is_bankid_verified,
    start_authentication,
)


bankid_bp = Blueprint("bankid", __name__)


@bankid_bp.post("/auth")
def auth():
    data = request.get_json(silent=True) or {}

    try:
        result = start_authentication(data.get("personalNumber"))
    except ValueError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 400
    except BankIdError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 502

    return jsonify({
        "success": True,
        **result,
    })


@bankid_bp.post("/collect")
def collect():
    data = request.get_json(silent=True) or {}

    try:
        result = collect_authentication(data.get("orderRef"))
    except BankIdError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 400

    return jsonify({
        "success": True,
        **result,
    })


@bankid_bp.get("/status")
def status():
    return jsonify({
        "success": True,
        "verified": is_bankid_verified(),
    })


@bankid_bp.post("/logout")
def logout():
    clear_bankid_verification()
    return jsonify({
        "success": True,
    })
