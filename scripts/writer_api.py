import hmac
from pathlib import Path
import sqlite3
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from followups import create_followup, control_followup

DATABASE = Path("/ledger/owner.sqlite")
POLICY = Path("/policy/sources.json")
KEY = Path("/writer/writer.key")


def authenticate(authorization: str = Header(default="")):
    key = KEY.read_text().strip()
    expected = "Bearer " + key
    if not key or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "Unauthorized")


app = FastAPI(title="Ibis owner follow-ups", dependencies=[Depends(authenticate)])


class FollowupInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: str = Field(strict=True, min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]*$")
    parent_request: str = Field(strict=True, min_length=1, max_length=160)
    instruction: str = Field(strict=True, min_length=1, max_length=8192)
    acceptance: str = Field(strict=True, min_length=1, max_length=4096)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    execution_profile: Literal["fbm_mobile_version"] | None = None
    start_paused: bool = Field(strict=True, default=False)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/followups", operation_id="create_owner_followup")
def create_owner_followup(body: FollowupInput):
    """Queue a follow-up linked to an approved parent request; reuse its request ID on retry."""
    try:
        return create_followup(DATABASE, POLICY, **body.model_dump())
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Ledger conflict; review required") from error
    except (OSError, sqlite3.OperationalError) as error:
        raise HTTPException(503, "Owner ledger temporarily unavailable") from error


class ControlInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_name: str = Field(strict=True, min_length=1, max_length=120)
    control_id: str = Field(strict=True, min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]*$")
    action: Literal["pause", "resume", "cancel", "retry", "priority"]
    priority: Literal["low", "normal", "high", "urgent"] | None = None


@app.post("/followups/control", operation_id="control_owner_followup")
def control_owner_followup(body: ControlInput):
    """Pause, resume, cancel, retry a blocked follow-up, or change pending priority. Reuse control_id on retries."""
    try:
        return control_followup(DATABASE, POLICY, **body.model_dump())
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Ledger conflict; review required") from error
    except (OSError, sqlite3.OperationalError) as error:
        raise HTTPException(503, "Owner ledger temporarily unavailable") from error


# Explicit staging opt-in only. The package and private scheduler directory must
# be mounted by an authorized operator; the existing installer does not do this.
import os as _development_os

_development_read_dir = _development_os.environ.get("IBIS_DEVELOPMENT_READ_DIR")
if _development_read_dir:
    if not Path(_development_read_dir).is_absolute():
        raise ValueError("Development review directory must be absolute")
    from development_agent.review import DevelopmentReviewReader
    from development_agent.review_http import attach_writer
    attach_writer(app, lambda: DevelopmentReviewReader(DATABASE, POLICY, _development_read_dir))
