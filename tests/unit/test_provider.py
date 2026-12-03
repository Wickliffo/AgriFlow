# Batch 6 — provider outcome tests
from app.integrations.providers import SimulatedPaymentProvider, SimulationScenario


def test_simulated_provider_success_returns_ack_and_callback() -> None:
    result = SimulatedPaymentProvider().submit(
        payment_id="payment-1",
        amount="100.0000",
        currency="KES",
        recipient_phone="+254700000001",
        scenario=SimulationScenario.SUCCESS,
    )

    assert result.accepted is True
    assert result.outcome == "ACKNOWLEDGED"
    assert result.provider_reference is not None
    assert result.callback_payload is not None
    assert result.callback_payload["result"] == "SUCCEEDED"


def test_simulated_provider_unknown_does_not_create_callback() -> None:
    result = SimulatedPaymentProvider().submit(
        payment_id="payment-2",
        amount="100.0000",
        currency="KES",
        recipient_phone="+254700000001",
        scenario=SimulationScenario.TIMEOUT,
    )

    assert result.accepted is False
    assert result.outcome == "UNKNOWN"
    assert result.provider_reference is None
    assert result.callback_payload is None
