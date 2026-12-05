"""Health and public service metadata response models."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["healthy"]
    service: Literal["CHIETA Data Lab API"]
    version: Literal["0.2.0"]
    environment: Literal["development", "test", "staging", "production"]


class CapabilityStatus(BaseModel):
    name: str
    status: str


class StatusResponse(BaseModel):
    service: Literal["CHIETA Data Lab API"]
    version: Literal["0.2.0"]
    environment: Literal["development", "test", "staging", "production"]
    apiVersion: Literal["v1"]
    capabilities: list[CapabilityStatus]
