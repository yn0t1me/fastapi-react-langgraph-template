"""Response contracts for service health endpoints."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Availability status that does not depend on external model credentials."""

    status: str = "ok"
