from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.friend import (
    FriendRequest,
    FriendRequestStatus,
    Friendship,
)
from app.models.user import Player


def normalize_friend_pair(player_a_id: int, player_b_id: int) -> tuple[int, int]:
    if player_a_id == player_b_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot perform this action with yourself",
        )
    return tuple(sorted((player_a_id, player_b_id)))


async def get_player_by_party_rk_or_404(db: AsyncSession, party_rk: int) -> Player:
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return player


async def get_player_by_username_or_404(db: AsyncSession, username: str) -> Player:
    result = await db.execute(select(Player).where(Player.username == username))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return player


async def get_friendship(
    db: AsyncSession, player_a_id: int, player_b_id: int
) -> Friendship | None:
    p1, p2 = normalize_friend_pair(player_a_id, player_b_id)
    result = await db.execute(
        select(Friendship).where(
            Friendship.player1_id == p1, Friendship.player2_id == p2
        )
    )
    return result.scalar_one_or_none()


async def ensure_are_friends(
    db: AsyncSession, player_a_id: int, player_b_id: int
) -> None:
    friendship = await get_friendship(db, player_a_id, player_b_id)
    if not friendship:
        raise HTTPException(status_code=403, detail="Players are not friends")


async def create_friend_request(
    db: AsyncSession, sender: Player, receiver: Player
) -> FriendRequest:
    normalize_friend_pair(sender.id, receiver.id)

    if await get_friendship(db, sender.id, receiver.id):
        raise HTTPException(status_code=409, detail="Players are already friends")

    existing_result = await db.execute(
        select(FriendRequest).where(
            or_(
                and_(
                    FriendRequest.sender_id == sender.id,
                    FriendRequest.receiver_id == receiver.id,
                ),
                and_(
                    FriendRequest.sender_id == receiver.id,
                    FriendRequest.receiver_id == sender.id,
                ),
            ),
            FriendRequest.status == FriendRequestStatus.PENDING,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Friend request already exists")

    request = FriendRequest(sender_id=sender.id, receiver_id=receiver.id)
    db.add(request)
    await db.commit()
    await db.refresh(request)
    return request


async def get_friend_request_or_404(db: AsyncSession, request_id: int) -> FriendRequest:
    request = await db.get(FriendRequest, request_id)
    if not request:
        raise HTTPException(status_code=404, detail="Friend request not found")
    return request


async def accept_friend_request(
    db: AsyncSession, request: FriendRequest, current_player: Player
) -> Friendship:
    if request.receiver_id != current_player.id:
        raise HTTPException(status_code=403, detail="Cannot accept this request")
    if request.status != FriendRequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Friend request is not pending")

    request.status = FriendRequestStatus.ACCEPTED
    request.responded_at = datetime.utcnow()

    p1, p2 = normalize_friend_pair(request.sender_id, request.receiver_id)
    friendship = Friendship(player1_id=p1, player2_id=p2)
    db.add(friendship)
    await db.commit()
    await db.refresh(friendship)
    return friendship


async def decline_friend_request(
    db: AsyncSession, request: FriendRequest, current_player: Player
) -> FriendRequest:
    if request.receiver_id != current_player.id:
        raise HTTPException(status_code=403, detail="Cannot decline this request")
    if request.status != FriendRequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Friend request is not pending")

    request.status = FriendRequestStatus.DECLINED
    request.responded_at = datetime.utcnow()
    await db.commit()
    await db.refresh(request)
    return request


async def cancel_friend_request(
    db: AsyncSession, request: FriendRequest, current_player: Player
) -> FriendRequest:
    if request.sender_id != current_player.id:
        raise HTTPException(status_code=403, detail="Cannot cancel this request")
    if request.status != FriendRequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Friend request is not pending")

    request.status = FriendRequestStatus.CANCELED
    request.responded_at = datetime.utcnow()
    await db.commit()
    await db.refresh(request)
    return request


async def remove_friendship(
    db: AsyncSession, current_player: Player, other_player: Player
) -> None:
    friendship = await get_friendship(db, current_player.id, other_player.id)
    if not friendship:
        raise HTTPException(status_code=404, detail="Friendship not found")
    await db.delete(friendship)
    await db.commit()
