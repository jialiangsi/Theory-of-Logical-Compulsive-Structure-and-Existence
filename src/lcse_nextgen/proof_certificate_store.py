"""Reference in-memory immutable proof certificate store for tests and local runs."""
from __future__ import annotations

import json
import threading
from datetime import datetime

from .proof_certificate import ProofCertificate, proof_certificate_from_payload
from .proof_certificate_v2 import ProofCertificateV2

Certificate = ProofCertificate | ProofCertificateV2


def _canonical(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class InMemoryProofCertificateStore:
    """Thread-safe content-addressed store; not a production persistence backend."""

    def __init__(self):
        self._records: dict[str, str] = {}
        self._lock = threading.RLock()

    def put(self, certificate: Certificate, *, now: datetime | None = None) -> Certificate:
        if not isinstance(certificate, (ProofCertificate, ProofCertificateV2)):
            raise ValueError("PROOF_CERTIFICATE_TYPE_INVALID")
        payload = certificate.to_payload()
        certificate_digest = certificate.certificate_digest
        canonical = _canonical(payload)
        with self._lock:
            existing = self._records.get(certificate_digest)
            if existing is not None and existing != canonical:
                raise ValueError("PROOF_CERTIFICATE_IMMUTABLE_CONFLICT")
            self._records.setdefault(certificate_digest, canonical)
            return proof_certificate_from_payload(json.loads(self._records[certificate_digest]))

    def get(self, certificate_digest: str) -> Certificate | None:
        if not isinstance(certificate_digest, str) or len(certificate_digest) != 64:
            raise ValueError("PROOF_CERTIFICATE_DIGEST_INVALID")
        with self._lock:
            payload = self._records.get(certificate_digest)
            if payload is None:
                return None
            certificate = proof_certificate_from_payload(json.loads(payload))
            if certificate.certificate_digest != certificate_digest:
                raise ValueError("PROOF_CERTIFICATE_STORE_DIGEST_MISMATCH")
            return certificate

    def verify_integrity(self) -> bool:
        with self._lock:
            for certificate_digest, payload in self._records.items():
                try:
                    certificate = proof_certificate_from_payload(json.loads(payload))
                except (TypeError, ValueError, json.JSONDecodeError):
                    return False
                if certificate.certificate_digest != certificate_digest:
                    return False
            return True

    def __len__(self) -> int:
        with self._lock:
            return len(self._records)
