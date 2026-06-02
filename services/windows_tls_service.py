from functools import lru_cache
from pathlib import Path
import os
import ssl
from threading import Lock

import certifi
from requests.adapters import HTTPAdapter


SERVER_AUTH_OID = "1.3.6.1.5.5.7.3.1"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
_windows_ca_bundle_lock = Lock()


def windows_cert_is_trusted_for_server_auth(trust):
    return trust is True or (
        isinstance(trust, (set, frozenset)) and SERVER_AUTH_OID in trust
    )


class WindowsTrustTlsAdapter(HTTPAdapter):
    def __init__(self, ca_bundle_path, relax_x509_strict=True):
        self.ca_bundle_path = ca_bundle_path
        self.relax_x509_strict = relax_x509_strict
        super().__init__()

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        ssl_context = ssl.create_default_context(cafile=self.ca_bundle_path)

        if self.relax_x509_strict and hasattr(ssl, "VERIFY_X509_STRICT"):
            ssl_context.verify_flags &= ~ssl.VERIFY_X509_STRICT

        pool_kwargs["ssl_context"] = ssl_context
        return super().init_poolmanager(
            connections,
            maxsize,
            block=block,
            **pool_kwargs,
        )


@lru_cache(maxsize=8)
def build_windows_ca_bundle(filename):
    if os.name != "nt" or not hasattr(ssl, "enum_certificates"):
        return None

    with _windows_ca_bundle_lock:
        pem_blocks = set()

        for store_name in ("ROOT", "CA"):
            for cert_bytes, encoding, trust in ssl.enum_certificates(store_name):
                if (
                    encoding == "x509_asn"
                    and windows_cert_is_trusted_for_server_auth(trust)
                ):
                    pem_blocks.add(ssl.DER_cert_to_PEM_cert(cert_bytes))

        if not pem_blocks:
            return None

        bundle_path = PROJECT_ROOT / "instance" / filename
        bundle_path.parent.mkdir(parents=True, exist_ok=True)
        base_bundle = Path(certifi.where()).read_text(encoding="ascii")
        bundle_path.write_text(
            f"{base_bundle}\n{''.join(sorted(pem_blocks))}",
            encoding="ascii",
        )
        return str(bundle_path)
