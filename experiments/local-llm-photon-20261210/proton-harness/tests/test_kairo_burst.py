import unittest

from proton_harness import (
    AdmissionState,
    HarnessMode,
    KairoBurstSubmission,
    MessageKind,
    ProtocolMessage,
    ProtonKairoBurstAdapter,
    goal_hash,
)


class FakeKairoCarrier:
    def __init__(self):
        self.calls = []

    def submit_committed_payload(self, payload, *, session_id, transaction_id):
        self.calls.append((payload, session_id, transaction_id))


class KairoBurstAdapterTests(unittest.TestCase):
    def test_adapter_delegates_transport_to_kairo(self):
        carrier = FakeKairoCarrier()
        adapter = ProtonKairoBurstAdapter(carrier)
        message = ProtocolMessage(
            message_id="m1",
            session_id="s1",
            turn_id=1,
            sender="a",
            recipient="b",
            kind=MessageKind.HANDOFF,
            mode=HarnessMode.REASONING,
            goal_hash=goal_hash("goal"),
        )
        submission = adapter.submit(message, admission=AdmissionState.LIVE_ACCEPTED)
        self.assertIsInstance(submission, KairoBurstSubmission)
        self.assertEqual(len(carrier.calls), 1)
        decoded = adapter.decode_committed_payload(carrier.calls[0][0])
        self.assertEqual(decoded.as_dict(), message.as_dict())


if __name__ == "__main__":
    unittest.main()
