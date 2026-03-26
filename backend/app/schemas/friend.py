from datetime import datetime

from pydantic import BaseModel

from app.models.friend import FriendChallengeStatus, FriendRequestStatus


class FriendOut(BaseModel):
    id: int
    party_rk: int
    username: str
    avatar_url: str | None
    rating: int
    league: str
    friendship_created_at: datetime


class FriendRequestCreate(BaseModel):
    username: str


class FriendRequestPlayerOut(BaseModel):
    id: int
    party_rk: int
    username: str
    avatar_url: str | None
    rating: int
    league: str


class FriendRequestOut(BaseModel):
    id: int
    status: FriendRequestStatus
    created_at: datetime
    responded_at: datetime | None
    sender: FriendRequestPlayerOut
    receiver: FriendRequestPlayerOut


class FriendChallengePlayerOut(BaseModel):
    id: int
    party_rk: int
    username: str
    avatar_url: str | None
    rating: int
    league: str


class FriendChallengeOut(BaseModel):
    id: int
    status: FriendChallengeStatus
    match_id: int | None
    created_at: datetime
    responded_at: datetime | None
    expires_at: datetime | None
    challenger: FriendChallengePlayerOut
    challenged: FriendChallengePlayerOut
