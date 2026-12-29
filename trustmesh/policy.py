"""Pure deterministic authorization evaluation."""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class Decision(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


@dataclass(frozen=True)
class Request:
    agent_id: str
    resource: str
    action: str
    now: datetime
    agent_active: bool


@dataclass(frozen=True)
class Grant:
    agent_id: str
    resource: str
    action: str
    effect: Decision
    policy_id: str
    expires_at: datetime | None = None
    revoked: bool = False


@dataclass(frozen=True)
class Result:
    decision: Decision
    policy_id: str | None
    reason: str


def evaluate(request: Request, grants: list[Grant]) -> Result:
    if not request.agent_active:
        return Result(Decision.DENY, None, "Agent is not active.")
    def is_unexpired(expiry: datetime | None) -> bool:
        if expiry is None:
            return True
        # SQLite may return a naive datetime for a timezone-aware SQL column.
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return expiry > request.now

    applicable = [g for g in grants if g.agent_id == request.agent_id
                  and g.resource == request.resource and g.action == request.action
                  and not g.revoked and is_unexpired(g.expires_at)]
    # Explicit deny wins every conflict. Otherwise approval wins over allow.
    for effect in (Decision.DENY, Decision.REQUIRE_APPROVAL, Decision.ALLOW):
        matches = sorted((g for g in applicable if g.effect == effect), key=lambda g: g.policy_id)
        if matches:
            reasons = {Decision.DENY: "Explicit deny policy matched.",
                       Decision.REQUIRE_APPROVAL: "Human approval is required.",
                       Decision.ALLOW: "Allow policy matched."}
            return Result(effect, matches[0].policy_id, reasons[effect])
    return Result(Decision.DENY, None, "No active matching grant; access is denied by default.")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
