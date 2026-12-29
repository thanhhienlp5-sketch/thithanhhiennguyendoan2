import hmac
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

class SecurityManager:
    def __init__(self, secret_key: str, max_drift_seconds: int = 900):
        self.secret_key = secret_key
        self.max_drift_seconds = max_drift_seconds

    def canonicalize_data(self, data: Dict[str, Any]) -> str:
        """Canonicalize payload keys in alphabetical order (A-Z)."""
        filtered_items = {
            k: str(v) for k, v in data.items()
            if k != "signature" and v is not None and str(v).strip() != ""
        }
        sorted_keys = sorted(filtered_items.keys())
        return "&".join(f"{k}={filtered_items[k]}" for k in sorted_keys)

    def generate_signature(self, data: Dict[str, Any]) -> str:
        """Generate HMAC-SHA256 cryptographic signature."""
        canonical_str = self.canonicalize_data(data)
        return hmac.new(
            key=self.secret_key.encode("utf-8"),
            msg=canonical_str.encode("utf-8"),
            digestmod=hashlib.sha256
        ).hexdigest()

    def verify_timestamp(self, client_timestamp_iso: str) -> bool:
        """Verify request timestamp to prevent Replay Attacks."""
        try:
            client_time = datetime.fromisoformat(
                client_timestamp_iso.replace("Z", "+00:00")
            )
            now_time = datetime.now(timezone.utc)
            return abs((now_time - client_time).total_seconds()) <= self.max_drift_seconds
        except Exception:
            return False

    def verify_signature(self, received_data: Dict[str, Any], signature: str) -> bool:
        """Constant-time HMAC-SHA256 comparison against Timing Attacks."""
        expected_signature = self.generate_signature(received_data)
        return hmac.compare_digest(expected_signature, signature)

    def validate_inbound_request(self, payload: Dict[str, Any]) -> Tuple[bool, str]:
        """Multi-layer inbound security validation."""
        if "signature" not in payload:
            return False, "MISSING_SIGNATURE"
        if "timestamp" not in payload:
            return False, "MISSING_TIMESTAMP"
        if not self.verify_timestamp(payload["timestamp"]):
            return False, "TIMESTAMP_EXPIRED"
        if not self.verify_signature(payload, payload["signature"]):
            return False, "INVALID_SIGNATURE"
        return True, "SUCCESS"