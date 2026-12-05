from datetime import datetime, timezone
import math
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from shared.profiles import RANGES


class SensorEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=128)
    machine_id: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    temperature: float | None = None
    vibration: float | None = None
    pressure: float | None = None
    rpm: float | None = None
    voltage: float | None = None
    current: float | None = None
    lubrication_level: float | None = None

    @field_validator("timestamp")
    @classmethod
    def valid_time(cls, value):
        if value.tzinfo is None:
            raise ValueError("timestamp must include UTC offset")
        value = value.astimezone(timezone.utc)
        if (value - datetime.now(timezone.utc)).total_seconds() > 60:
            raise ValueError("timestamp is in the future")
        return value

    @model_validator(mode="after")
    def valid_sensors(self):
        for name, (low, high) in RANGES.items():
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or not low <= value <= high):
                raise ValueError(f"{name} outside valid range [{low}, {high}]")
        return self


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    threshold: float | None = None
    cooldown: float | None = None
    simulation_speed: float | None = None
    drift_window: int | None = None
    drift_min_samples: int | None = None

    @model_validator(mode="after")
    def check(self):
        for name, low, high in [
            ("threshold", 0.4, 0.99),
            ("cooldown", 0, 86400),
            ("simulation_speed", 0.1, 200),
            ("drift_window", 20, 2000),
            ("drift_min_samples", 10, 1000),
        ]:
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or not low <= value <= high):
                raise ValueError(f"{name} must be between {low} and {high}")
        return self


class Scenario(BaseModel):
    machine_id: str
    scenario: str
