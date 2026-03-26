"""
Admin rewards router:
  GET    /api/v1/admin/rewards           — list all rewards (optional: cluster, threshold)
  POST   /api/v1/admin/rewards           — create a reward
  PATCH  /api/v1/admin/rewards/{id}      — update a reward
  DELETE /api/v1/admin/rewards/{id}      — soft-delete (is_active=False)
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin
from app.models.path_of_glory import ClusterReward
from app.schemas.path_of_glory import (
    ClusterRewardCreate,
    ClusterRewardOut,
    ClusterRewardUpdate,
)
from app.services.admin_auth import require_admin

router = APIRouter(tags=["admin"])


@router.get("/rewards", response_model=list[ClusterRewardOut])
async def list_rewards(
    cluster: str | None = Query(None),
    threshold: int | None = Query(None),
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ClusterReward)
    if cluster is not None:
        stmt = stmt.where(ClusterReward.cluster == cluster)
    if threshold is not None:
        stmt = stmt.where(ClusterReward.rating_threshold == threshold)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post("/rewards", response_model=ClusterRewardOut, status_code=201)
async def create_reward(
    body: ClusterRewardCreate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    reward = ClusterReward(
        cluster=body.cluster,
        rating_threshold=body.rating_threshold,
        title=body.title,
        description=body.description,
    )
    db.add(reward)
    await db.commit()
    await db.refresh(reward)
    return reward


@router.patch("/rewards/{reward_id}", response_model=ClusterRewardOut)
async def update_reward(
    reward_id: int,
    body: ClusterRewardUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    reward = await db.get(ClusterReward, reward_id)
    if reward is None:
        raise HTTPException(status_code=404, detail="Reward not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(reward, field, value)
    await db.commit()
    await db.refresh(reward)
    return reward


@router.delete("/rewards/{reward_id}", response_model=ClusterRewardOut)
async def delete_reward(
    reward_id: int,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    reward = await db.get(ClusterReward, reward_id)
    if reward is None:
        raise HTTPException(status_code=404, detail="Reward not found")
    reward.is_active = False
    await db.commit()
    await db.refresh(reward)
    return reward
