from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """
    Schema for system health check status.
    """
    status: str = Field(default="healthy", description="Application service status")
    version: str = Field(..., description="API version string")
    environment: str = Field(..., description="Active runtime environment")
    database: str = Field(..., description="Database connectivity status")
    ml_model_version: str = Field(..., description="Current loaded ML model version")
