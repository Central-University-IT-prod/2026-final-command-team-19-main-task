from __future__ import annotations

from pydantic import BaseModel


class MilestoneOut(BaseModel):
    threshold: int
    title: str | None
    description: str | None
    is_unlocked: bool
    cluster: str | None

    model_config = {"from_attributes": True}


class PathOfGloryOut(BaseModel):
    rating: int
    milestones: list[MilestoneOut]


class ClusterRewardOut(BaseModel):
    id: int
    cluster: str
    rating_threshold: int
    title: str
    description: str | None
    is_active: bool

    model_config = {"from_attributes": True}


class ClusterRewardCreate(BaseModel):
    cluster: str
    rating_threshold: int
    title: str
    description: str | None = None


class ClusterRewardUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    is_active: bool | None = None
