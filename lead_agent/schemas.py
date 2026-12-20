"""Pydantic models shared across the agent."""
from typing import Literal

from pydantic import BaseModel, Field


class Person(BaseModel):
    name: str
    title: str | None = None
    linkedin_url: str | None = None


class CompanyIntel(BaseModel):
    """What the LLM must return."""

    company_overview: str = Field(..., min_length=10, max_length=500)
    target_audience: str = Field(..., min_length=3, max_length=300)
    contact_emails: list[str] = Field(default_factory=list)
    leadership: list[Person] = Field(default_factory=list)
    data_confidence_score: float = Field(..., ge=0.0, le=1.0)


class UsageInfo(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    llm_calls: int = 0
    estimated_cost_usd: float = 0.0


class DomainResult(BaseModel):
    domain: str
    status: Literal["ok", "partial", "failed"]
    pages_fetched: list[str] = Field(default_factory=list)
    pages_failed: list[str] = Field(default_factory=list)
    company_overview: str | None = None
    target_audience: str | None = None
    contact_emails: list[str] = Field(default_factory=list)
    leadership: list[Person] = Field(default_factory=list)
    data_confidence_score: float = 0.0
    errors: list[str] = Field(default_factory=list)
    usage: UsageInfo = Field(default_factory=UsageInfo)


class RunOutput(BaseModel):
    generated_at: str
    model: str
    results: list[DomainResult]
    totals: UsageInfo


class PageResult(BaseModel):
    url: str
    status_code: int | None = None
    html: str = ""
    error: str | None = None


class Hints(BaseModel):
    emails: set[str] = Field(default_factory=set)
    linkedin_urls: set[str] = Field(default_factory=set)
