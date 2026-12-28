"""Pydantic v2 schemas for Dynamic CMS Pages & Sections."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CmsSectionDTO(BaseModel):
    id: str
    kind: str = Field(default="hero", max_length=50)
    order: int = 0
    enabled: bool = True
    heading: str = ""
    subheading: str | None = None
    body: str | None = None
    cta_label: str | None = None
    cta_href: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class CmsPageUpsertDTO(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    page_type: str = Field(default="MARKETING", max_length=50)
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=500)
    og_image_url: str | None = Field(default=None, max_length=500)
    sections: list[CmsSectionDTO] = Field(default_factory=list)
    change_note: str | None = Field(default=None, max_length=500)


class CmsPageDTO(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    page_type: str
    status: str
    seo_title: str | None
    seo_description: str | None
    og_image_url: str | None
    published_version: int
    published_at: datetime | None
    sections: list[dict[str, Any]] = Field(default_factory=list)
    updated_at: datetime
