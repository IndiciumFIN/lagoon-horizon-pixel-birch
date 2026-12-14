"""Avaliador de política fail-closed. Não substitui OPA; decide localmente com HOLD explícito."""
from dataclasses import dataclass


@dataclass
class PolicyDecision:
    allow: bool
    policy_id: str
    policy_digest: str
    reason: str
    evaluator_ok: bool = True


class PolicyEvaluator:
    def __init__(self) -> None:
        self.revoked: set[str] = set()

    def evaluate(self, policy_id: str, operation: str, tenant_id: str) -> PolicyDecision:
        if not policy_id or not tenant_id:
            return PolicyDecision(False, policy_id or "", "", "MISSING_CONTEXT", True)
        if policy_id in self.revoked:
            return PolicyDecision(False, policy_id, "revoked", "POLICY_REVOKED", True)
        if operation not in ("read", "draft"):
            return PolicyDecision(False, policy_id, "local", "EFFECT_REQUIRES_REVIEW", True)
        return PolicyDecision(True, policy_id, "local-v1", "READ_ALLOWED", True)

    def fail_closed(self) -> PolicyDecision:
        return PolicyDecision(False, "", "", "EVALUATOR_UNAVAILABLE", False)
