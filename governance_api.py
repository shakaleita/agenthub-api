"""Optional governance endpoints; separate operator review credential."""
import hmac
import json
import os
import sqlite3
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from agenthub_governance import Ledger, Conflict, Missing

router = APIRouter(prefix="/api/governance", tags=["Governance"])


class Proposal(BaseModel):
    request_id: str = Field(min_length=1, max_length=120)
    tool: str = Field(min_length=1, max_length=120)
    arguments: dict = Field(default_factory=dict)


class Review(BaseModel):
    verdict: Literal["approved", "rejected"]
    proposal_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


def ledger():
    return Ledger(os.getenv("DATABASE_PATH", "app.db"))


def invoke(operation):
    try:
        return operation()
    except Conflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except Missing as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "Invalid governance input") from exc
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, "Decision ledger unavailable") from exc


@router.post("/proposals")
def propose(payload: Proposal):
    try:
        policy = json.loads(os.getenv("AGENTHUB_POLICY", "{}"))
    except (ValueError, RecursionError) as exc:
        raise HTTPException(503, "Invalid governance policy configuration") from exc
    return invoke(lambda: ledger().propose(
        payload.request_id, payload.tool, payload.arguments, policy))


@router.post("/proposals/{request_id}/review")
def review(request_id: str, payload: Review,
           x_review_token: str = Header(default="")):
    secret = os.getenv("AGENTHUB_REVIEW_TOKEN", "")
    api_secret = os.getenv("API_TOKEN", "")
    if not secret or secret == api_secret:
        raise HTTPException(503, "Separate review credential is required")
    if not hmac.compare_digest(x_review_token.encode(), secret.encode()):
        raise HTTPException(401, "Review credential required")
    return invoke(lambda: ledger().review(request_id, payload.verdict, payload.proposal_hash))


@router.get("/proposals/{request_id}")
def history(request_id: str):
    return invoke(lambda: ledger().history(request_id))


@router.get("/verify")
def verify(expected_head: str | None = None):
    return invoke(lambda: ledger().verify(expected_head))
