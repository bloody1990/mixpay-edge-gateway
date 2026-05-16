"""Path-based routing table + generic request context enrichment."""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class RouteTarget:
    prefix: str
    upstream: str
    strip_prefix: bool = True
    gather_headers: list[str] = field(default_factory=list)


ROUTES: list[RouteTarget] = [
    RouteTarget("/v1/checkout", "http://checkout-orchestrator:8080", strip_prefix=False, gather_headers=["X-MixPay-Payer-Id", "X-Forwarded-For"]),
    RouteTarget("/v1/payment-links", "http://payments-api:8080"),
    RouteTarget("/v1/auth", "http://payments-api:8080"),
    RouteTarget("/v1/transfers", "http://payments-api:8080"),
    RouteTarget("/v1/connections", "http://payments-api:8080"),
    RouteTarget("/v1/conversion", "http://payments-api:8080"),
    RouteTarget("/v1/fees", "http://payments-api:8080"),
    RouteTarget("/v1/tokens", "http://payments-api:8080"),
    RouteTarget("/internal/v1/catalog", "http://integrations-catalog:8000", strip_prefix=False),
    RouteTarget("/internal/v1/intel", "http://edge-gateway:8080", strip_prefix=False),
]


def resolve(path: str) -> Optional[RouteTarget]:
    for r in ROUTES:
        if path.startswith(r.prefix):
            return r
    return None


def build_context(headers: dict[str, str], path: str, method: str) -> dict[str, Any]:
    """Generic information gathering — attached to downstream requests as X-MixPay-Context."""
    return {
        "path": path,
        "method": method,
        "payerId": headers.get("x-mixpay-payer-id"),
        "requestId": headers.get("x-mixpay-request-id"),
        "forwardedFor": headers.get("x-forwarded-for"),
        "userAgent": headers.get("user-agent"),
        "acceptLanguage": headers.get("accept-language"),
        "edgeRegion": headers.get("x-mixpay-edge-region", "eu-west-1"),
    }
