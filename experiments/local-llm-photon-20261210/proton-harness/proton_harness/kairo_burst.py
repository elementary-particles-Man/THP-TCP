"""Thin PROTON boundary for the completed COSM-KAIRO burst transport.

This module is an adapter contract only. It does not implement Header/Data/
Footer, retry, checksum, or 4KB commit logic; those remain owned by KAIRO.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .protocol import AdmissionState, ProtocolMessage


class KairoBurstCarrier(Protocol):
    """Implemented by the existing COSM-KAIRO/kairo-net integration."""

    def submit_committed_payload(
        self,
        payload: bytes,
        *,
        session_id: str,
        transaction_id: str,
    ) -> None:
        """Accept one logical payload after KAIRO's own burst commit."""


@dataclass(frozen=True)
class KairoBurstSubmission:
    transaction_id: str
    session_id: str
    thp_frame: bytes


class ProtonKairoBurstAdapter:
    """Maps a PROTON semantic message to KAIRO's committed-payload boundary."""

    def __init__(self, carrier: KairoBurstCarrier) -> None:
        self.carrier = carrier

    def prepare(
        self,
        message: ProtocolMessage,
        *,
        admission: AdmissionState,
    ) -> KairoBurstSubmission:
        return KairoBurstSubmission(
            transaction_id=message.message_id,
            session_id=message.session_id,
            thp_frame=message.frame(admission=admission),
        )

    def submit(
        self,
        message: ProtocolMessage,
        *,
        admission: AdmissionState,
    ) -> KairoBurstSubmission:
        submission = self.prepare(message, admission=admission)
        self.carrier.submit_committed_payload(
            submission.thp_frame,
            session_id=submission.session_id,
            transaction_id=submission.transaction_id,
        )
        return submission

    @staticmethod
    def decode_committed_payload(payload: bytes) -> ProtocolMessage:
        """Decode only a payload KAIRO has already committed."""

        return ProtocolMessage.from_frame(payload)
