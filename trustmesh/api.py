"""HTTP boundary for registration, policy administration, and enforcement."""
import base64
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .db import Agent, AuditEvent, GrantRow, SessionLocal
from .policy import Decision, Grant, Request, Result, evaluate, utcnow

app = FastAPI(title="TRUSTMESH", version="0.1.0", description="Agent identity and authorization foundation")
_cors_origins = [origin.strip() for origin in os.getenv(
    "TRUSTMESH_CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])
_challenges: dict[tuple[str, str], tuple[float, int]] = {}
_challenge_guard = threading.Lock()
_agent_locks_guard = threading.Lock()
_agent_locks: dict[str, threading.RLock] = {}
_SIGNING_KEY = os.getenv("TRUSTMESH_SIGNING_KEY", "").encode()
_TOKEN_TTL = int(os.getenv("TRUSTMESH_TOKEN_TTL_SECONDS", "900"))


def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    owner: str = Field(min_length=1, max_length=256)
    description: str = Field(default="", max_length=1000)
    capabilities: list[str] = Field(default_factory=list, max_length=64)
    public_key_b64: str = Field(min_length=40, max_length=128)


class GrantIn(BaseModel):
    agent_id: str = Field(min_length=36, max_length=36)
    resource: str = Field(min_length=1, max_length=256)
    action: str = Field(min_length=1, max_length=64)
    effect: Decision
    expires_at: datetime | None = None

    @field_validator("expires_at")
    @classmethod
    def expiry_must_include_timezone(cls, value: datetime | None):
        if value is not None and value.tzinfo is None:
            raise ValueError("expires_at must include a timezone, such as a UTC offset.")
        return value


class StatusIn(BaseModel):
    status: str = Field(min_length=1, max_length=16)


class ExecuteIn(BaseModel):
    resource: str = Field(min_length=1, max_length=256)
    action: str = Field(min_length=1, max_length=64)


def admin_check(authorization: str | None):
    expected = os.getenv("TRUSTMESH_ADMIN_TOKEN")
    if not expected:
        raise HTTPException(503, "Operator administration is disabled until TRUSTMESH_ADMIN_TOKEN is configured.")
    if len(expected.encode()) < 32:
        raise HTTPException(503, "TRUSTMESH_ADMIN_TOKEN must contain at least 32 bytes.")
    if not authorization or not hmac.compare_digest(authorization, f"Bearer {expected}"):
        raise HTTPException(401, "Operator authentication required.")


def token_for(agent_id: str, credential_version: int) -> str:
    if len(_SIGNING_KEY) < 32:
        raise HTTPException(503, "Token signing is unavailable; configure a 32-byte TRUSTMESH_SIGNING_KEY.")
    expires = int(time.time()) + _TOKEN_TTL
    body = f"{agent_id}.{credential_version}.{expires}"
    sig = hmac.new(_SIGNING_KEY, body.encode(), "sha256").hexdigest()
    return f"{body}.{sig}"


def _token_claims(token: str) -> tuple[str, int, int]:
    if len(_SIGNING_KEY) < 32:
        raise HTTPException(503, "Token signing is unavailable; configure a 32-byte TRUSTMESH_SIGNING_KEY.")
    try:
        if len(token) > 256:
            raise ValueError("token too long")
        agent_id, version_s, exp_s, sig = token.split(".", 3)
        version = int(version_s)
        exp = int(exp_s)
    except (ValueError, TypeError):
        raise HTTPException(401, "Invalid agent token.")
    body = f"{agent_id}.{version_s}.{exp_s}"
    expected = hmac.new(_SIGNING_KEY, body.encode(), "sha256").hexdigest()
    if not hmac.compare_digest(sig, expected) or exp <= int(time.time()):
        raise HTTPException(401, "Invalid or expired agent token.")
    return agent_id, version, exp


def authenticated_agent(authorization: str | None, db: Session) -> Agent:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Agent bearer token required.")
    agent_id, version, _ = _token_claims(authorization[7:])
    agent = db.get(Agent, agent_id)
    if not agent or agent.status != "ACTIVE" or agent.credential_version != version:
        raise HTTPException(401, "Agent is not active.")
    return agent


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/ready")
def readiness():
    try:
        with SessionLocal() as db:
            db.execute(select(Agent.id).limit(1))
    except SQLAlchemyError:
        raise HTTPException(503, "Database readiness check failed.")
    return {"status": "ready"}


@app.post("/v1/agents", status_code=201)
def register(body: RegisterIn, db: Session = Depends(db_session)):
    try:
        raw_key = base64.b64decode(body.public_key_b64, validate=True)
        Ed25519PublicKey.from_public_bytes(raw_key)
    except Exception:
        raise HTTPException(422, "public_key_b64 must encode a 32-byte Ed25519 public key.")
    agent_id = str(uuid.uuid4())
    agent = Agent(id=agent_id, name=body.name, owner=body.owner, description=body.description,
                  capabilities_json=json.dumps(body.capabilities), public_key_b64=body.public_key_b64)
    db.add(agent)
    db.commit()
    return {"agent_id": agent.id, "status": agent.status, "created_at": agent.created_at}


@app.post("/v1/agents/{agent_id}/challenge")
def challenge(agent_id: str, db: Session = Depends(db_session)):
    if not db.get(Agent, agent_id):
        raise HTTPException(401, "Agent is not active.")
    with _agent_lock(agent_id):
        agent = db.get(Agent, agent_id)
        if not agent or agent.status != "ACTIVE":
            raise HTTPException(401, "Agent is not active.")
        nonce = secrets.token_urlsafe(32)
        with _challenge_guard:
            now = time.monotonic()
            for key, (deadline, _) in list(_challenges.items()):
                if deadline <= now:
                    _challenges.pop(key, None)
            if len(_challenges) >= 10000:
                raise HTTPException(503, "Authentication challenge capacity is temporarily full.")
            _challenges[(agent_id, nonce)] = (now + 60, agent.credential_version)
        return {"challenge": nonce, "credential_version": agent.credential_version, "expires_in_seconds": 60}


class AuthIn(BaseModel):
    challenge: str = Field(min_length=32, max_length=128)
    signature_b64: str = Field(min_length=80, max_length=128)


class CredentialIn(BaseModel):
    public_key_b64: str = Field(min_length=40, max_length=128)


def _agent_lock(agent_id: str) -> threading.RLock:
    with _agent_locks_guard:
        return _agent_locks.setdefault(agent_id, threading.RLock())


def _auth_message(agent_id: str, version: int, challenge_value: str) -> bytes:
    return f"TRUSTMESH-AUTH-V1\n{agent_id}\n{version}\n{challenge_value}".encode()


@app.post("/v1/agents/{agent_id}/authenticate")
def authenticate(agent_id: str, body: AuthIn, db: Session = Depends(db_session)):
    with _agent_lock(agent_id):
        agent = db.get(Agent, agent_id)
        key = (agent_id, body.challenge)
        with _challenge_guard:
            challenge_data = _challenges.get(key)
        if not agent or agent.status != "ACTIVE" or not challenge_data or challenge_data[0] <= time.monotonic() or challenge_data[1] != agent.credential_version:
            raise HTTPException(401, "Missing or expired challenge.")
        try:
            signature = base64.b64decode(body.signature_b64, validate=True)
            raw_key = base64.b64decode(agent.public_key_b64, validate=True)
            Ed25519PublicKey.from_public_bytes(raw_key).verify(
                signature, _auth_message(agent_id, challenge_data[1], body.challenge))
        except (ValueError, InvalidSignature):
            raise HTTPException(401, "Agent signature is invalid.")
        with _challenge_guard:
            _challenges.pop(key, None)
        return {"access_token": token_for(agent_id, agent.credential_version), "token_type": "bearer", "expires_in": _TOKEN_TTL}


@app.get("/v1/agents")
def list_agents(authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    return [{"agent_id": a.id, "name": a.name, "owner": a.owner, "status": a.status, "created_at": a.created_at}
            for a in db.scalars(select(Agent).order_by(Agent.created_at.desc())).all()]


@app.put("/v1/agents/{agent_id}/status")
def set_status(agent_id: str, body: StatusIn, authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    if body.status not in {"ACTIVE", "SUSPENDED", "REVOKED"}:
        raise HTTPException(422, "Status must be ACTIVE, SUSPENDED, or REVOKED.")
    with _agent_lock(agent_id):
        agent = db.get(Agent, agent_id)
        if not agent:
            raise HTTPException(404, "Agent not found.")
        if agent.status == "REVOKED" and body.status != "REVOKED":
            raise HTTPException(409, "Revoked agent credentials cannot be reactivated.")
        if agent.status != body.status:
            agent.credential_version += 1
        agent.status = body.status
        if body.status == "REVOKED" and agent.revoked_at is None:
            agent.revoked_at = utcnow()
        db.commit()
        return {"agent_id": agent.id, "status": agent.status}


@app.put("/v1/agents/{agent_id}/credential")
def rotate_credential(agent_id: str, body: CredentialIn,
                      authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    try:
        raw_key = base64.b64decode(body.public_key_b64, validate=True)
        Ed25519PublicKey.from_public_bytes(raw_key)
    except Exception:
        raise HTTPException(422, "public_key_b64 must encode a 32-byte Ed25519 public key.")
    with _agent_lock(agent_id):
        agent = db.get(Agent, agent_id)
        if not agent:
            raise HTTPException(404, "Agent not found.")
        if agent.status == "REVOKED":
            raise HTTPException(409, "Revoked agent credentials cannot be rotated.")
        agent.public_key_b64 = body.public_key_b64
        agent.credential_version += 1
        db.commit()
        return {"agent_id": agent.id, "credential_version": agent.credential_version}


@app.post("/v1/grants", status_code=201)
def create_grant(body: GrantIn, authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    if not db.get(Agent, body.agent_id):
        raise HTTPException(404, "Agent not found.")
    if body.expires_at and body.expires_at <= utcnow():
        raise HTTPException(422, "Grant expiration must be in the future.")
    row = GrantRow(id=str(uuid.uuid4()), agent_id=body.agent_id, resource=body.resource, action=body.action,
                   effect=body.effect.value, expires_at=body.expires_at)
    db.add(row)
    db.commit()
    return {"policy_id": row.id, "agent_id": row.agent_id, "resource": row.resource,
            "action": row.action, "effect": row.effect, "expires_at": row.expires_at}


@app.get("/v1/grants")
def list_grants(authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    return [{"policy_id": g.id, "agent_id": g.agent_id, "resource": g.resource, "action": g.action,
             "effect": g.effect, "expires_at": g.expires_at, "revoked": g.revoked}
            for g in db.scalars(select(GrantRow).order_by(GrantRow.id)).all()]


@app.delete("/v1/grants/{policy_id}")
def revoke_grant(policy_id: str, authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    row = db.get(GrantRow, policy_id)
    if not row:
        raise HTTPException(404, "Policy not found.")
    row.revoked = True
    db.commit()
    return {"policy_id": row.id, "revoked": True}


def synthetic_read(resource: str, action: str) -> dict:
    """Safe demo tool: returns one fixed in-memory file, never accesses the host filesystem."""
    if resource != "demo://welcome.txt" or action != "read":
        raise HTTPException(404, "Synthetic resource or action not found.")
    return {"resource": resource, "content": "TRUSTMESH synthetic protected file.\n"}


@app.post("/v1/gateway/execute")
def execute(body: ExecuteIn, authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Agent bearer token required.")
    claims = _token_claims(authorization[7:])
    with _agent_lock(claims[0]):
        agent = authenticated_agent(authorization, db)
        grants = db.scalars(select(GrantRow).where(GrantRow.agent_id == agent.id)).all()
        if body.resource != "demo://welcome.txt" or body.action != "read":
            result = Result(Decision.DENY, None, "Requested tool or action is unavailable.")
        else:
            result = evaluate(Request(agent.id, body.resource, body.action, utcnow(), agent.status == "ACTIVE"),
                              [Grant(g.agent_id, g.resource, g.action, Decision(g.effect), g.id, g.expires_at, g.revoked) for g in grants])
        correlation_id = str(uuid.uuid4())
        event = AuditEvent(id=str(uuid.uuid4()), agent_id=agent.id, action=body.action, resource=body.resource,
                           decision=result.decision.value, policy_id=result.policy_id, reason=result.reason,
                           correlation_id=correlation_id)
        db.add(event)
        db.commit()
        payload = {"decision": result.decision.value, "reason": result.reason, "policy_id": result.policy_id,
                   "correlation_id": correlation_id}
        if result.decision == Decision.ALLOW:
            payload["result"] = synthetic_read(body.resource, body.action)
        return payload


@app.get("/v1/audit-events")
def audit_events(agent_id: str | None = None, decision: str | None = None,
                 limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0),
                 authorization: str | None = Header(default=None),
                 db: Session = Depends(db_session)):
    admin_check(authorization)
    query = select(AuditEvent)
    if agent_id: query = query.where(AuditEvent.agent_id == agent_id)
    if decision: query = query.where(AuditEvent.decision == decision.upper())
    rows = db.scalars(query.order_by(AuditEvent.timestamp.desc()).offset(offset).limit(limit)).all()
    return [{"event_id": e.id, "agent_id": e.agent_id, "timestamp": e.timestamp, "action": e.action,
             "resource": e.resource, "decision": e.decision, "policy_id": e.policy_id,
             "reason": e.reason, "correlation_id": e.correlation_id} for e in rows]


@app.get("/v1/agents/{agent_id}")
def agent_detail(agent_id: str, authorization: str | None = Header(default=None), db: Session = Depends(db_session)):
    admin_check(authorization)
    a = db.get(Agent, agent_id)
    if not a: raise HTTPException(404, "Agent not found.")
    return {"agent_id": a.id, "name": a.name, "owner": a.owner, "description": a.description,
            "capabilities": json.loads(a.capabilities_json), "status": a.status, "created_at": a.created_at}
