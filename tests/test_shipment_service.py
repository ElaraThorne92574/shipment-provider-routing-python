import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from shipment_service import ShipmentEvent, ShipmentException, route_for


def test_provider_unavailable_excludes_that_provider_for_delivery():
    event = ShipmentEvent("ship-1042", "delivered", "carrier-a")
    problem = ShipmentException("ship-1042", "provider_unavailable", "carrier-a")

    decision = route_for(event, problem)

    assert decision.capability == "delivery"
    assert decision.exclude == "carrier-a"
