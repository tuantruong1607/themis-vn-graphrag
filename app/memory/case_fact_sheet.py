"""Structured Case Fact Sheet Memory for tracking user project parameters."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class CaseFactSheet(BaseModel):
    """Tracks project and legal case facts across multiple conversation turns."""

    project_name: str | None = None
    industry: str | None = None
    project_group: Literal["Nhóm I", "Nhóm II", "Nhóm III", "Nhóm IV"] | None = None
    capacity: str | None = None
    location: str | None = None
    has_sensitive_factors: bool | None = None
    has_dtm: bool | None = None
    has_gpmt: bool | None = None
    custom_facts: dict[str, Any] = Field(default_factory=dict)

    def is_empty(self) -> bool:
        return (
            self.project_name is None
            and self.industry is None
            and self.project_group is None
            and self.capacity is None
            and self.location is None
            and not self.custom_facts
        )

    def to_context_string(self) -> str:
        """Format the active facts into a concise Vietnamese context string for prompts."""
        if self.is_empty():
            return ""

        parts: list[str] = []
        if self.project_name:
            parts.append(f"- Tên dự án: {self.project_name}")
        if self.industry:
            parts.append(f"- Ngành nghề hoạt động: {self.industry}")
        if self.project_group:
            parts.append(f"- Phân loại dự án: {self.project_group}")
        if self.capacity:
            parts.append(f"- Quy mô/Công suất: {self.capacity}")
        if self.location:
            parts.append(f"- Địa điểm triển khai: {self.location}")
        if self.has_sensitive_factors is not None:
            parts.append(f"- Có yếu tố nhạy cảm môi trường: {'Có' if self.has_sensitive_factors else 'Không'}")
        if self.has_dtm is not None:
            parts.append(f"- Đã có ĐTM: {'Đã có' if self.has_dtm else 'Chưa có'}")
        if self.has_gpmt is not None:
            parts.append(f"- Đã có Giấy phép MT: {'Đã có' if self.has_gpmt else 'Chưa có'}")

        for k, v in self.custom_facts.items():
            parts.append(f"- {k}: {v}")

        return "HỒ SƠ THAM SỐ DỰ ÁN ĐANG THEO DÕI:\n" + "\n".join(parts)
