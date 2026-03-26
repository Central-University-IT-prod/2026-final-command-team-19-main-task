"""
Business logic for "Путь Славы" — milestone-based personalized rewards.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.path_of_glory import ClusterReward, PlayerPathReward
from app.models.stats import PlayerStats
from app.models.user import Player
from app.services.ml_client import get_cluster

MILESTONES = [1200, 1400, 1600]


@dataclass
class MilestoneInfo:
    threshold: int
    reward_title: str | None
    reward_description: str | None
    is_unlocked: bool
    cluster: str | None


async def get_or_assign_path_rewards(
    db: AsyncSession, player: Player
) -> list[MilestoneInfo]:
    """
    Return milestone info for the player, assigning rewards for any unassigned thresholds.
    """
    # Load existing assignments
    result = await db.execute(
        select(PlayerPathReward).where(PlayerPathReward.player_id == player.id)
    )
    existing: list[PlayerPathReward] = list(result.scalars().all())
    assigned_thresholds = {r.rating_threshold: r for r in existing}

    missing_thresholds = [t for t in MILESTONES if t not in assigned_thresholds]

    cluster: str | None = None
    if missing_thresholds:
        cluster = await get_cluster(player.party_rk)

        for threshold in missing_thresholds:
            # Pick a random active reward for this cluster+threshold
            rewards_result = await db.execute(
                select(ClusterReward).where(
                    ClusterReward.cluster == cluster,
                    ClusterReward.rating_threshold == threshold,
                    ClusterReward.is_active.is_(True),
                )
            )
            available: list[ClusterReward] = list(rewards_result.scalars().all())

            reward_id: int | None = None
            if available:
                chosen = random.choice(available)  # noqa: S311
                reward_id = chosen.id

            assignment = PlayerPathReward(
                player_id=player.id,
                rating_threshold=threshold,
                reward_id=reward_id,
                cluster=cluster,
            )
            db.add(assignment)
            assigned_thresholds[threshold] = assignment

        await db.commit()

        # Refresh new assignments to get DB-populated fields
        for threshold in missing_thresholds:
            await db.refresh(assigned_thresholds[threshold])

    # Use max_rating so unlocked rewards are never lost on derank
    stats_result = await db.execute(
        select(PlayerStats).where(PlayerStats.player_id == player.id)
    )
    stats: PlayerStats | None = stats_result.scalar_one_or_none()
    peak_rating = stats.max_rating if stats else player.rating

    # Build result
    milestones: list[MilestoneInfo] = []
    for threshold in MILESTONES:
        assignment = assigned_thresholds.get(threshold)
        reward_title: str | None = None
        reward_description: str | None = None
        reward_cluster: str | None = None

        if assignment:
            reward_cluster = assignment.cluster
            if assignment.reward_id is not None:
                reward = await db.get(ClusterReward, assignment.reward_id)
                if reward:
                    reward_title = reward.title
                    reward_description = reward.description

        milestones.append(
            MilestoneInfo(
                threshold=threshold,
                reward_title=reward_title,
                reward_description=reward_description,
                is_unlocked=peak_rating >= threshold,
                cluster=reward_cluster,
            )
        )

    return milestones
