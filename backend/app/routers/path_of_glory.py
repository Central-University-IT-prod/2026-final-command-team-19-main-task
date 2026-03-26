from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import Player
from app.schemas.path_of_glory import MilestoneOut, PathOfGloryOut
from app.services.auth import get_current_player
from app.services.path_of_glory import get_or_assign_path_rewards

router = APIRouter(prefix="/path-of-glory", tags=["path-of-glory"])


@router.get("", response_model=PathOfGloryOut)
async def get_path_of_glory(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    milestones = await get_or_assign_path_rewards(db, current_player)
    return PathOfGloryOut(
        rating=current_player.rating,
        milestones=[
            MilestoneOut(
                threshold=m.threshold,
                title=m.reward_title,
                description=m.reward_description,
                is_unlocked=m.is_unlocked,
                cluster=m.cluster,
            )
            for m in milestones
        ],
    )
