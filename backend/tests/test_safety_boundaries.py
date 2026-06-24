from app.core.safety import PROHIBITED_ROUTE_TERMS
from app.main import app


def test_api_does_not_expose_trading_or_broker_surfaces():
    route_paths = [getattr(route, "path", "").lower() for route in app.routes if getattr(route, "path", None)]
    for term in PROHIBITED_ROUTE_TERMS:
        assert all(term not in path for path in route_paths), f"Prohibited route term exposed: {term}"
