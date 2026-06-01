# Helpers for building absolute URLs that work across deployments.
#
# The base URL is taken from the live request whenever there is one, so Stripe
# redirects and landing-page links point at whatever host is actually serving
# the app (127.0.0.1 during local dev, *.pythonanywhere.com in production)
# without needing a hardcoded DOMAIN. When there is no request context (e.g. the
# background subscription checker) we fall back to the DOMAIN config, then to a
# local default.

from flask import current_app, has_request_context, request


LOCAL_DEFAULT = "http://127.0.0.1:5000"


def get_base_url():
    if has_request_context():
        return request.url_root.rstrip("/")

    configured = current_app.config.get("DOMAIN")
    return (configured or LOCAL_DEFAULT).rstrip("/")
