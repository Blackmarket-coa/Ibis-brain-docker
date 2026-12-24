"""Optional authenticated route attachments; use only on existing owner-auth apps."""
import sqlite3
from urllib.error import HTTPError, URLError

from fastapi import HTTPException, Query

from .review import Conflict, ResponseError, fetch_review


def attach_writer(app, reader):
    def checked(fn):
        try:
            return fn(reader())
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(409, "Development record unavailable in current scope/state") from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(503, "Development storage unavailable") from exc

    @app.get("/development/status", operation_id="read_development_status")
    def status(request_name: str = Query(min_length=1, max_length=120)):
        return checked(lambda bridge: bridge.status(request_name))

    @app.get("/development/artifact", operation_id="read_development_artifact")
    def artifact(request_name: str = Query(min_length=1, max_length=120),
                 path: str = Query(min_length=1, max_length=240)):
        return checked(lambda bridge: bridge.artifact(request_name, path))


def attach_connector(app, opener, key_file):
    def fetch(route, params):
        try:
            return fetch_review(route, params, opener(), key_file())
        except Conflict as exc:
            raise HTTPException(409, "Development retrieval rejected") from exc
        except HTTPError as exc:
            if exc.code in (409, 422):
                raise HTTPException(exc.code, "Development retrieval rejected") from exc
            raise HTTPException(503, "Development writer unavailable") from exc
        except (OSError, URLError) as exc:
            raise HTTPException(503, "Development writer unavailable") from exc
        except ResponseError as exc:
            raise HTTPException(502, "Development response verification failed") from exc

    @app.get("/development/status", operation_id="read_development_status")
    def status(request_name: str = Query(min_length=1, max_length=120)):
        return fetch("status", {"request_name":request_name})

    @app.get("/development/artifact", operation_id="read_development_artifact")
    def artifact(request_name: str = Query(min_length=1, max_length=120),
                 path: str = Query(min_length=1, max_length=240)):
        return fetch("artifact", {"request_name":request_name, "path":path})
