# Batch 6 — provider integration boundary
from dataclasses import dataclass
from enum import StrEnum
from uuid import uuid4


class SimulationScenario(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    UNKNOWN = "unknown"
    DELAYED = "delayed"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class ProviderSubmission:
    accepted: bool
    provider_reference: str | None
    outcome: str
    callback_payload: dict[str, object] | None


class SimulatedPaymentProvider:
    name = "simulated"

    def submit(
        self,
        *,
        payment_id: str,
        amount: str,
        currency: str,
        recipient_phone: str,
        scenario: SimulationScenario = SimulationScenario.SUCCESS,
    ) -> ProviderSubmission:
        provider_reference = f"SIM-{uuid4().hex[:16].upper()}"
        base_payload: dict[str, object] = {
            "provider": self.name,
            "provider_reference": provider_reference,
            "payment_id": payment_id,
            "amount": amount,
            "currency": currency,
            "recipient_phone": recipient_phone,
        }
        if scenario in {SimulationScenario.TIMEOUT, SimulationScenario.UNKNOWN}:
            return ProviderSubmission(
                accepted=False,
                provider_reference=None,
                outcome="UNKNOWN",
                callback_payload=None,
            )
        if scenario == SimulationScenario.FAILURE:
            base_payload.update({"result": "FAILED", "result_code": "INSUFFICIENT_FUNDS"})
            return ProviderSubmission(True, provider_reference, "ACKNOWLEDGED", base_payload)
        if scenario == SimulationScenario.DELAYED:
            base_payload.update({"result": "SUCCEEDED", "delivery": "delayed"})
            return ProviderSubmission(True, provider_reference, "ACKNOWLEDGED", base_payload)
        if scenario == SimulationScenario.DUPLICATE:
            base_payload.update({"result": "SUCCEEDED", "delivery": "duplicate"})
            return ProviderSubmission(True, provider_reference, "ACKNOWLEDGED", base_payload)
        base_payload.update({"result": "SUCCEEDED"})
        return ProviderSubmission(True, provider_reference, "ACKNOWLEDGED", base_payload)
