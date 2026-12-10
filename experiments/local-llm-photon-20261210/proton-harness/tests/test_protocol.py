import hashlib
import unittest

from proton_harness import (
    AdmissionState,
    ClaimStatus,
    F_CONT,
    Evidence,
    HarnessMode,
    MessageKind,
    Progress,
    ProtocolError,
    ProtocolMessage,
    THP_TOKEN_UPDATE,
    decode_thp_frame,
    fragment_thp_payload,
    goal_hash,
    reassemble_thp_fragments,
)


class ProtocolTests(unittest.TestCase):
    def make_message(self):
        goal = "verify the local Vulkan backend"
        evidence = hashlib.sha256(b"backend-info").hexdigest()
        return ProtocolMessage(
            message_id="m1",
            session_id="s1",
            turn_id=1,
            sender="commander",
            recipient="worker",
            kind=MessageKind.HANDOFF,
            mode=HarnessMode.REASONING,
            goal_hash=goal_hash(goal),
            payload={"intent": "verify", "target": "Vulkan0"},
            evidence=(Evidence(evidence, ClaimStatus.CONFIRMED, "devices"),),
            progress=Progress("enumerate-device", "progress", "run-smoke", ("reports/device.json",)),
            capabilities=("vulkan", "streaming"),
        )

    def test_json_bootstrap_and_thp_binary_roundtrip(self):
        message = self.make_message()
        bootstrap = message.bootstrap_json()
        self.assertTrue(bootstrap.startswith(b"{"))
        self.assertEqual(ProtocolMessage.decode(bootstrap).as_dict(), message.as_dict())
        frame = message.frame(admission=AdmissionState.LIVE_ACCEPTED)
        parsed = decode_thp_frame(frame)
        self.assertEqual(parsed.token, 0x0B)
        self.assertEqual(parsed.flags, 0)
        decoded = ProtocolMessage.from_frame(frame)
        self.assertEqual(decoded.as_dict(), message.as_dict())
        self.assertEqual(decoded.encode_cbor(), message.encode_cbor())

    def test_live_binary_requires_explicit_admission(self):
        with self.assertRaises(ProtocolError):
            self.make_message().frame()

    def test_update_token_is_distinct_from_continuation_and_roundtrips(self):
        message = ProtocolMessage(
            message_id="u1",
            session_id="s1",
            turn_id=1,
            sender="a",
            recipient="b",
            kind=MessageKind.UPDATE,
            mode=HarnessMode.REASONING,
            goal_hash=goal_hash("goal"),
            payload={"u": ["issue", "challenge", "evidence", "next", "blocker", 1, [128, 128, 128, 0, 0, 128, 0]]},
        )
        frame = message.frame(admission=AdmissionState.LIVE_ACCEPTED)
        self.assertEqual(decode_thp_frame(frame).token, THP_TOKEN_UPDATE)
        self.assertEqual(ProtocolMessage.from_frame(frame).as_dict(), message.as_dict())

    def test_update_id_wire_layout_roundtrips_without_tag_content(self):
        message = ProtocolMessage(
            message_id="u2",
            session_id="s1",
            turn_id=2,
            sender="a",
            recipient="b",
            kind=MessageKind.UPDATE,
            mode=HarnessMode.REASONING,
            goal_hash=goal_hash("goal"),
            payload={"u": [bytes.fromhex("0102030405060708"), 3, 1, bytes((128, 128, 128, 0, 0, 128, 0))]},
        )
        frame = message.frame(admission=AdmissionState.LIVE_ACCEPTED)
        decoded = ProtocolMessage.from_frame(frame)
        self.assertEqual(decode_thp_frame(frame).token, THP_TOKEN_UPDATE)
        self.assertEqual(decoded.as_dict(), message.as_dict())
        self.assertNotIn("issue", decoded.payload)

    def test_thp_fragmentation_reassembles(self):
        payload = b"0123456789" * 300
        frames = fragment_thp_payload(
            0x0B,
            payload,
            max_datagram=1200,
            message_id=b"0123456789abcdef",
        )
        self.assertGreater(len(frames), 1)
        self.assertTrue(decode_thp_frame(frames[0]).flags & F_CONT)
        token, rebuilt = reassemble_thp_fragments(frames)
        self.assertEqual(token, 0x0B)
        self.assertEqual(rebuilt, payload)

    def test_hidden_reasoning_is_rejected(self):
        message = self.make_message()
        with self.assertRaises(ProtocolError):
            ProtocolMessage(
                **{**message.__dict__, "payload": {"chain_of_thought": "do not transmit this"}}
            ).encode()

    def test_invalid_goal_hash_is_rejected(self):
        message = self.make_message()
        with self.assertRaises(ProtocolError):
            ProtocolMessage(
                **{**message.__dict__, "goal_hash": "not-a-hash"}
            ).encode()


if __name__ == "__main__":
    unittest.main()

