"""
Patch ssl.create_default_context so edge-tts (which does not expose SSL options)
uses either no verification or a custom CA bundle when behind corporate proxy/VPN.
"""

import logging
import ssl
from typing import Optional

_ORIGINAL_CREATE_DEFAULT_CONTEXT = ssl.create_default_context
_logger = logging.getLogger(__name__)


def apply_ssl_patch(verify_ssl: bool, ca_bundle: Optional[str]) -> None:
    """
    Patch ssl.create_default_context so edge-tts uses the given SSL behavior.
    - verify_ssl=False: disable certificate verification.
    - ca_bundle set: use custom CA bundle file.
    - both: use custom CA (verify_ssl effectively True for custom CA).
    """
    if verify_ssl and not ca_bundle:
        return

    def _patched_create_default_context(*args: object, **kwargs: object) -> ssl.SSLContext:
        if not verify_ssl:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return ctx
        if ca_bundle:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.load_verify_locations(cafile=ca_bundle)
            return ctx
        return _ORIGINAL_CREATE_DEFAULT_CONTEXT(*args, **kwargs)

    ssl.create_default_context = _patched_create_default_context  # type: ignore[assignment]
    _logger.info("SSL patch applied: verify_ssl=%s, ca_bundle=%s", verify_ssl, bool(ca_bundle))
