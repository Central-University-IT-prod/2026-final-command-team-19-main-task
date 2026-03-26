from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.friend import FriendRequest, FriendRequestStatus, Friendship
from app.models.user import Player
from app.schemas.friend import FriendOut, FriendRequestCreate, FriendRequestOut
from app.services.auth import get_current_player
from app.services.friends import (
    accept_friend_request,
    cancel_friend_request,
    create_friend_request,
    decline_friend_request,
    get_friend_request_or_404,
    get_player_by_username_or_404,
    remove_friendship,
)

router = APIRouter(prefix="/friends", tags=["friends"])


def _friend_payload(friend: Player, created_at) -> FriendOut:
    return FriendOut(
        id=friend.id,
        party_rk=friend.party_rk,
        username=friend.username,
        avatar_url=friend.avatar_url,
        rating=friend.rating,
        league=friend.league,
        friendship_created_at=created_at,
    )


def _request_player_payload(player: Player) -> dict:
    return {
        "id": player.id,
        "party_rk": player.party_rk,
        "username": player.username,
        "avatar_url": player.avatar_url,
        "rating": player.rating,
        "league": player.league,
    }


async def _request_out(db: AsyncSession, request: FriendRequest) -> FriendRequestOut:
    sender = await db.get(Player, request.sender_id)
    receiver = await db.get(Player, request.receiver_id)
    return FriendRequestOut(
        id=request.id,
        status=request.status,
        created_at=request.created_at,
        responded_at=request.responded_at,
        sender=_request_player_payload(sender),
        receiver=_request_player_payload(receiver),
    )


@router.get("/", response_model=list[FriendOut])
async def list_friends(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Friendship).where(
            or_(
                Friendship.player1_id == current_player.id,
                Friendship.player2_id == current_player.id,
            )
        )
    )
    friendships = result.scalars().all()
    friends = []
    for friendship in friendships:
        friend_id = (
            friendship.player2_id
            if friendship.player1_id == current_player.id
            else friendship.player1_id
        )
        friend = await db.get(Player, friend_id)
        if friend:
            friends.append(_friend_payload(friend, friendship.created_at))
    return friends


@router.get("/requests/incoming", response_model=list[FriendRequestOut])
async def list_incoming_requests(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FriendRequest)
        .where(
            FriendRequest.receiver_id == current_player.id,
            FriendRequest.status == FriendRequestStatus.PENDING,
        )
        .order_by(FriendRequest.created_at.desc())
    )
    return [await _request_out(db, request) for request in result.scalars().all()]


@router.get("/requests/outgoing", response_model=list[FriendRequestOut])
async def list_outgoing_requests(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FriendRequest)
        .where(
            FriendRequest.sender_id == current_player.id,
            FriendRequest.status == FriendRequestStatus.PENDING,
        )
        .order_by(FriendRequest.created_at.desc())
    )
    return [await _request_out(db, request) for request in result.scalars().all()]


@router.post(
    "/requests", response_model=FriendRequestOut, status_code=status.HTTP_201_CREATED
)
async def send_friend_request(
    body: FriendRequestCreate,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    receiver = await get_player_by_username_or_404(db, body.username)
    request = await create_friend_request(db, current_player, receiver)
    return await _request_out(db, request)


@router.post("/requests/{request_id}/accept", response_model=FriendOut)
async def accept_request(
    request_id: int,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    request = await get_friend_request_or_404(db, request_id)
    friendship = await accept_friend_request(db, request, current_player)
    friend_id = (
        friendship.player2_id
        if friendship.player1_id == current_player.id
        else friendship.player1_id
    )
    friend = await db.get(Player, friend_id)
    if not friend:
        raise HTTPException(status_code=404, detail="Player not found")
    return _friend_payload(friend, friendship.created_at)


@router.post("/requests/{request_id}/decline", response_model=FriendRequestOut)
async def decline_request(
    request_id: int,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    request = await get_friend_request_or_404(db, request_id)
    request = await decline_friend_request(db, request, current_player)
    return await _request_out(db, request)


@router.delete("/requests/{request_id}", response_model=FriendRequestOut)
async def cancel_request(
    request_id: int,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    request = await get_friend_request_or_404(db, request_id)
    request = await cancel_friend_request(db, request, current_player)
    return await _request_out(db, request)


@router.delete("/{username}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_friend(
    username: str,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    other_player = await get_player_by_username_or_404(db, username)
    await remove_friendship(db, current_player, other_player)
