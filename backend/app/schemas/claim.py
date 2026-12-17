from decimal import Decimal
from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ClaimStatus = Literal[
    "new", "pending", "under_review", "review_required",
    "in_progress", "draft", "submitted", "resolved", "closed",
]


class ClaimCreate(BaseModel):
    claim_number: str = Field(min_length=1, max_length=100)
    organization_id: str = Field(min_length=1, max_length=100)
    patient_reference: str = Field(min_length=1, max_length=100)
    payer_name: str = Field(min_length=1, max_length=200)
    billed_amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    denial_code: Optional[str] = Field(default=None, max_length=50)
    denial_reason: Optional[str] = None
    status: ClaimStatus = "new"

    @field_validator("claim_number", "organization_id", "patient_reference", "payer_name")
    @classmethod
    def strip_required_strings(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank.")
        return value

    @field_validator("billed_amount")
    @classmethod
    def normalize_amount(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"))


class ClaimUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_reference: Optional[str] = Field(default=None, max_length=100)
    payer_name: Optional[str] = Field(default=None, max_length=200)
    billed_amount: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    denial_code: Optional[str] = Field(default=None, max_length=50)
    denial_reason: Optional[str] = None

    @field_validator("billed_amount")
    @classmethod
    def normalize_amount(cls, value):
        if value is not None:
            return value.quantize(Decimal("0.01"))
        return value


class ClaimStatusUpdate(BaseModel):
    status: ClaimStatus
    reason: Optional[str] = Field(default=None, max_length=500)


class ClaimArchiveRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ClaimListResponse(BaseModel):
    items: list[dict]
    total: int
    page: int
    page_size: int
    pages: int
