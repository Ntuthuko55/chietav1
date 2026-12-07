"""Validated predictive-analytics inputs."""

from typing import Literal

from pydantic import BaseModel, Field


class ScenarioInput(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    target_type: Literal["indicator", "programme"]
    target_id: str = Field(min_length=1, max_length=240)
    financial_year: str = Field(min_length=1, max_length=24)
    data_origin: Literal["SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED"]
    scenario_type: Literal[
        "continue_trend", "historical_average", "improvement_per_period", "required_rate"
    ]
    value: float | None = Field(default=None, ge=-100, le=1000)


class ScenarioUpdate(BaseModel):
    value: float | None = Field(default=None, ge=-100, le=1000)
