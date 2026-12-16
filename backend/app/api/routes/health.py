from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.infrastructure.database.engine import check_database_connection

router = APIRouter(tags=["health"])


def database_available() -> bool:
    return check_database_connection()


@router.get("/health")
def health(
    response: Response,
    db_ok: Annotated[bool, Depends(database_available)],
) -> dict[str, str]:
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "degraded", "database": "unavailable"}
    return {"status": "ok", "database": "ok"}
