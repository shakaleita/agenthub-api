"""Local control plane; public MCP process never imports this module."""
import os
from pathlib import Path
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Literal
from agenthub_lab import simulate, benchmark
from model_router import run_model, metrics, BudgetExceeded, DuplicateRun, ProviderFailure

router = APIRouter(prefix="/api/control", tags=["Control plane"])


class Scenario(BaseModel):
    tool: str = Field(min_length=1,max_length=120)
    action: Literal["read","draft","write","publish","delete","transfer"]
    policy: Literal["allow","review","deny"] = "review"
    external: bool = False
    sensitive: bool = False


class ModelRun(BaseModel):
    agent: str = Field(min_length=1,max_length=120)
    run_id: str = Field(min_length=1,max_length=120)
    candidates: list[str] = Field(min_length=1,max_length=8)
    prompt: str = Field(min_length=1,max_length=4000)


@router.post("/simulate")
def simulation(payload: Scenario):
    try:
        return simulate(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(422, "Invalid scenario") from exc


@router.get("/benchmark")
def evaluate():
    return benchmark()


@router.get("/metrics")
def report():
    return {"providers": metrics(os.getenv("DATABASE_PATH","app.db"))}


@router.post("/models/run")
def model(payload: ModelRun, x_agent_token: str = Header(default="")):
    try:
        return run_model(os.getenv("DATABASE_PATH","app.db"),
                         payload.agent,x_agent_token,payload.run_id,payload.candidates,payload.prompt)
    except PermissionError as exc:
        raise HTTPException(403, "Agent or provider not authorized") from exc
    except BudgetExceeded as exc:
        raise HTTPException(429, "Reservation budget exhausted") from exc
    except DuplicateRun as exc:
        raise HTTPException(409, "Duplicate model run") from exc
    except ProviderFailure as exc:
        raise HTTPException(502, "Model provider failed; reservation retained") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, "Invalid run or configuration") from exc


@router.get("/mission-control", response_class=HTMLResponse)
def dashboard():
    return Path(__file__).with_name("mission_control.html").read_text(encoding="utf-8")
