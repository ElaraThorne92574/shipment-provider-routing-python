"""Route shipment capability decisions during a provider migration."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    event_type: str
    provider: str


@dataclass(frozen=True)
class ProofOfDelivery:
    shipment_id: str
    file_reference: str
    signed_by: str


@dataclass(frozen=True)
class ShipmentException:
    shipment_id: str
    code: str
    provider: str


@dataclass(frozen=True)
class RouteDecision:
    capability: str
    exclude: str | None


def route_for(event: ShipmentEvent, problem: ShipmentException | None = None) -> RouteDecision:
    """Turn an observable shipment state into the account routing write."""
    excluded = problem.provider if problem and problem.code == "provider_unavailable" else None
    return RouteDecision(
        capability="delivery",
        exclude=excluded,
    )


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected ({code})")
        self.code = code
        self.detail = detail
        self.status = status


class RoutingClient:
    def __init__(self, api_key: str, opener: Any = urllib.request.urlopen) -> None:
        self.api_key = api_key
        self.opener = opener

    def set_route(self, decision: RouteDecision) -> dict[str, Any]:
        body: dict[str, Any] = {
            "capability": decision.capability,
        }
        if decision.exclude is not None:
            body["exclude"] = decision.exclude
        request = urllib.request.Request(
            "https://api.infrai.cc/v1/account/routing/set",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="PUT",
        )
        return self._send(request)

    def _send(self, request: urllib.request.Request) -> dict[str, Any]:
        for attempt in range(3):
            try:
                with self.opener(request) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except urllib.error.URLError as error:
                raise RuntimeError(f"transport error: {error.reason}") from error

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                code = str(error.get("code", "REQUEST_REJECTED"))
                if status == 429 and attempt < 2:
                    retry_after = getattr(error, "headers", {}).get("Retry-After") if hasattr(error, "headers") else None
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(code, error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")


def demo() -> None:
    event = ShipmentEvent("ship-1042", "delivered", "carrier-a")
    pod = ProofOfDelivery(event.shipment_id, "pod/ship-1042.pdf", "Mina")
    problem = ShipmentException(event.shipment_id, "provider_unavailable", "carrier-a")
    print({"event": event, "proof": pod, "decision": route_for(event, problem)})
    if os.environ.get("INFRAI_API_KEY"):
        print("remote request prepared for account.routing.set")


if __name__ == "__main__":
    demo()
