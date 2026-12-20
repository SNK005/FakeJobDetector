"""Pydantic request and response models (requirement B4/B6/C1: validate all inputs)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Role = Literal["user", "admin"]
Label = Literal["fraudulent", "genuine"]

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
SHORT, LONG = 300, 20_000                      # max lengths for short fields and long text fields


# ----------------------------------------------------------------------------- users and auth
class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    username: str = Field(min_length=3, max_length=30, examples=["jane_doe"])
    email: EmailStr
    password: str = Field(min_length=8, max_length=128, json_schema_extra={"format": "password"})

    @field_validator("username")
    @classmethod
    def username_format(cls, v: str) -> str:
        if not USERNAME_RE.match(v):
            raise ValueError("username may contain only letters, digits, '_', '.' and '-' (3-30 characters)")
        return v

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        checks = [any(c.islower() for c in v), any(c.isupper() for c in v), any(c.isdigit() for c in v)]
        if not all(checks):
            raise ValueError("password must contain at least one lowercase letter, one uppercase letter and one digit")
        return v

    @model_validator(mode="after")
    def password_not_username(self):
        if self.username.lower() in self.password.lower():
            raise ValueError("password must not contain the username")
        return self


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None


class UserAdminUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Optional[Role] = None
    is_active: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one(self):
        if self.role is None and self.is_active is None:
            raise ValueError("provide 'role' and/or 'is_active'")
        return self


class UserList(BaseModel):
    items: list[UserOut]
    total: int
    skip: int
    limit: int


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Seconds until the token expires")
    role: Role
    username: str


# ----------------------------------------------------------------------------- job postings and predictions
class JobPostingInput(BaseModel):
    """One job posting, in the same raw form as the Kaggle dataset (all text optional except title
    and description). Missing fields are treated exactly like missing values during training."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, json_schema_extra={"examples": [{
        "title": "Data Entry Clerk (Work From Home)",
        "description": "Earn $5000 weekly working from home. No experience needed. Send your bank details to start.",
        "company_profile": None, "requirements": "Internet connection", "benefits": "Weekly pay",
        "location": "US, TX, Houston", "salary_range": "4000-5000", "employment_type": "Part-time",
        "telecommuting": True, "has_company_logo": False, "has_questions": False}]})

    title: str = Field(min_length=1, max_length=SHORT)
    description: str = Field(min_length=1, max_length=LONG)
    company_profile: Optional[str] = Field(default=None, max_length=LONG)
    requirements: Optional[str] = Field(default=None, max_length=LONG)
    benefits: Optional[str] = Field(default=None, max_length=LONG)
    location: Optional[str] = Field(default=None, max_length=SHORT, description="e.g. 'US, NY, New York'")
    department: Optional[str] = Field(default=None, max_length=SHORT)
    salary_range: Optional[str] = Field(default=None, max_length=50, description="e.g. '40000-60000'")
    employment_type: Optional[str] = Field(default=None, max_length=SHORT)
    required_experience: Optional[str] = Field(default=None, max_length=SHORT)
    required_education: Optional[str] = Field(default=None, max_length=SHORT)
    industry: Optional[str] = Field(default=None, max_length=SHORT)
    function: Optional[str] = Field(default=None, max_length=SHORT)
    telecommuting: bool = False
    has_company_logo: bool = False
    has_questions: bool = False


class PredictionResult(BaseModel):
    label: Label
    is_fraudulent: bool
    fraud_probability: float = Field(ge=0, le=1, description="Calibrated probability of the fraudulent class")
    confidence: float = Field(ge=0, le=1, description="Probability of the predicted class")
    threshold: float = Field(description="Decision threshold chosen by cross-validation")
    model_version: str


# ---- analysis (explanations, risk, rule-based warnings, guidance). Stored with new predictions only;
# older records have no `analysis` and are returned with analysis = null.
class FeatureContribution(BaseModel):
    feature: str = Field(description="Preprocessed feature name, e.g. 'text__bank details'")
    label: str = Field(description="Plain-language description of the feature for this posting")
    block: str
    value: float = Field(description="Preprocessed feature value (TF-IDF weight, 0/1 flag or scaled number)")
    contribution: float = Field(description="Contribution in averaged calibrated model-score units (not probability)")


class InnerModelScore(BaseModel):
    decision: float
    calibrated_score: float
    probability: float


class ModelExplanation(BaseModel):
    method: str
    score_units: str
    base_score: float
    total_score: float
    other_features_contribution: float
    n_active_features: int
    towards_fraudulent: list[FeatureContribution]
    towards_genuine: list[FeatureContribution]
    models: list[InnerModelScore]
    probability_from_models: float
    limitations: list[str]


class RuleWarning(BaseModel):
    rule_id: str
    category: str
    category_label: str
    severity: Literal["high", "medium"]
    title: str
    explanation: str
    field: str
    start: int
    end: int
    matched_text: str
    source: Literal["rule"]


class RuleCheck(BaseModel):
    rules_version: str
    source: Literal["rule"]
    warnings: list[RuleWarning]
    ignored_negated: list[RuleWarning]
    n_high: int
    n_medium: int
    note: str


class RiskAssessment(BaseModel):
    level: Literal["low", "uncertain", "high"]
    label: str
    description: str
    source: Literal["model"]
    probability: float
    bands: dict[str, float]
    version: str


class ManualReview(BaseModel):
    recommended: bool
    source: Literal["rule"]
    reason: Optional[str] = None


class GuidanceItem(BaseModel):
    title: str
    text: str
    sources: list[str]
    trigger: Literal["rule", "risk", "general"]
    category: Optional[str] = None


class GuidanceSource(BaseModel):
    name: str
    url: str


class SafetyGuidance(BaseModel):
    items: list[GuidanceItem]
    sources: dict[str, GuidanceSource]
    version: str
    note: str


class PredictionAnalysis(BaseModel):
    analysis_version: str
    risk: RiskAssessment
    manual_review: ManualReview
    explanation: Optional[ModelExplanation] = Field(default=None, description="null if it could not be computed")
    warnings: RuleCheck
    guidance: SafetyGuidance


class PredictionOut(BaseModel):
    id: str
    user_id: str
    username: str
    input: JobPostingInput
    result: PredictionResult
    analysis: Optional[PredictionAnalysis] = Field(default=None, description="Not available for older predictions")
    feedback: Optional[Label] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class PredictionUpdate(BaseModel):
    """PUT /predictions/{id}: the user's own feedback on a stored prediction. The input and the
    model output are a historical record and cannot be changed."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    feedback: Optional[Label] = Field(default=None, description="What the user believes the posting really is")
    notes: Optional[str] = Field(default=None, max_length=2000)


class PredictionList(BaseModel):
    items: list[PredictionOut]
    total: int
    skip: int
    limit: int


# ----------------------------------------------------------------------------- misc
class ModelInfo(BaseModel):
    loaded: bool
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    model_description: Optional[str] = None
    threshold: Optional[float] = None
    n_features: Optional[int] = None
    trained_rows: Optional[int] = None
    created_at: Optional[str] = None
    loaded_at: Optional[datetime] = None
    error: Optional[str] = None


class Message(BaseModel):
    message: str
