from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class FileInfo(ApiModel):
    name: str
    size: int
    modified_at: str


class UploadResult(ApiModel):
    status: Literal["saved", "duplicate", "error"]
    original_name: str
    file: FileInfo | None = None
    error: str | None = None
    alert_evaluation: dict[str, Any] | None = None


class MappingJoin(ApiModel):
    sheet: str
    sales_key: str
    lookup_key: str
    label: str


class WorkbookMapping(ApiModel):
    sheet: str
    columns: dict[str, str]
    joins: dict[str, MappingJoin] = Field(default_factory=dict)


class QuestionRequest(ApiModel):
    file_name: str = Field(min_length=1, max_length=512)
    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=64)
    risk_file_names: list[str] = Field(default_factory=list, max_length=20)


class QuestionResponse(ApiModel):
    session_id: str
    file_name: str
    exchange: dict[str, Any]


class SourceFilters(ApiModel):
    month: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    start: date | None = None
    end: date | None = None
    Client: str | None = None
    Produit: str | None = None
    known_client: bool | None = None


class SourceRequest(ApiModel):
    file_name: str
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")
    title: str = ""
    amount: float | None = None
    filters: SourceFilters
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)


class ForecastRequest(ApiModel):
    file_name: str


class DiagnosisRequest(ApiModel):
    file_name: str
    previous_month: str | None = None
    current_month: str | None = None


class ComparisonRequest(ApiModel):
    first_file_name: str = Field(min_length=1, max_length=512)
    second_file_name: str = Field(min_length=1, max_length=512)


class SimulationRequest(ApiModel):
    file_name: str = Field(min_length=1, max_length=512)
    price_change: float = Field(default=0, ge=-100, le=10000)
    quantity_change: float = Field(default=0, ge=-100, le=10000)


class RiskAnalysisRequest(ApiModel):
    file_names: list[str] = Field(min_length=1, max_length=20)
    minimum_score: int = Field(default=30, ge=0, le=100)
    limit: int = Field(default=10, ge=1, le=100)


class AlertRuleCreate(ApiModel):
    type: Literal["baisse_ca_mensuel"] = "baisse_ca_mensuel"
    threshold: float = Field(ge=0, le=100)


class AlertEvaluationRequest(ApiModel):
    file_name: str = Field(min_length=1, max_length=512)


class AnnotationCreate(ApiModel):
    file_name: str = Field(min_length=1, max_length=512)
    target_type: Literal["response", "data_point", "chart"]
    target: dict[str, Any] = Field(default_factory=dict)
    comment: str = Field(min_length=1, max_length=2000)


class SharedReportCreate(ApiModel):
    session_id: str | None = Field(default=None, min_length=1, max_length=64)
    file_name: str | None = Field(default=None, min_length=1, max_length=512)
    title: str | None = Field(default=None, max_length=300)
    validity_days: int = Field(default=30, ge=1, le=365)
    comparison: Any | None = None
    simulation: Any | None = None
    alerts: Any | None = None
    risk_analysis: Any | None = None
    displayed_chart: Any | None = None
