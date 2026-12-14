"""Kernel fail-closed. Recusa efeitos sem política, evidência ou aprovação."""
from dataclasses import dataclass


@dataclass
class EffectRequest:
    tenant_id: str
    operation: str
    tool: str
    policy_allow: bool
    evidence_present: bool
    human_approved: bool
    quota_ok: bool
    kill_switch: bool = False


class Kernel:
    ALLOWED_TOOLS = frozenset({"local.read", "local.list"})

    def authorize_effect(self, req: EffectRequest) -> tuple[bool, str]:
        if req.kill_switch:
            return False, "KILL_SWITCH"
        if req.tool not in self.ALLOWED_TOOLS:
            return False, "TOOL_NOT_ALLOWLISTED"
        if not req.policy_allow:
            return False, "POLICY_DENY"
        if not req.evidence_present:
            return False, "EVIDENCE_MISSING"
        if req.operation not in ("read", "draft") and not req.human_approved:
            return False, "APPROVAL_REQUIRED"
        if not req.quota_ok:
            return False, "QUOTA_EXCEEDED"
        return True, "ALLOW"
