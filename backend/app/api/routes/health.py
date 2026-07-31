"""Health endpoint for local development and future infrastructure checks."""

from fastapi import APIRouter, status

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def get_health() -> HealthResponse:
    """Report that the HTTP application is available without probing providers."""

    return HealthResponse()
