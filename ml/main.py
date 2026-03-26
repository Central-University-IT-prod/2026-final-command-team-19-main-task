"""
ML microservice — bot move prediction + user targeting.

POST /predict  {"state": <game_state>, "bot_player_id": int}
GET  /cluster?party_rk=...  →  {"party_rk": ..., "cluster": "..."}
GET  /vector?party_rk=...   →  {"party_rk": ..., "vector": {...}}
GET  /health
"""
from __future__ import annotations

import asyncio
import os

import duckdb
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from bot import predict

BD_DIR = os.environ.get(
    "BD_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bd"),
)
TARGETING_DB = os.path.join(BD_DIR, "targeting.duckdb")

app = FastAPI(
    title="Triple Triad ML Service",
    docs_url="/",
    redoc_url=None,
    servers=[{"url": "/utils/ml", "description": "Production"}],
    version="1.0.0",
    description=(
        "ML-микросервис для игры Triple Triad.\n\n"
        "**Функции:**\n"
        "- **Bot prediction** — нейросеть выбирает лучший ход для бота на основе текущего состояния игры\n"
        "- **User targeting** — кластеризация пользователей по TF-IDF их транзакций (6 кластеров)\n\n"
        "**Архитектура модели:** MLP (91 → 64 → 32 → 1) на NumPy, обученная self-play.\n\n"
        "**Fallback chain:** Neural Network → Greedy heuristic → Random move."
    ),
    openapi_tags=[
        {
            "name": "Bot",
            "description": "Предсказание хода бота на основе текущего состояния игры Triple Triad. "
                           "Нейросеть оценивает все допустимые ходы и выбирает лучший.",
        },
        {
            "name": "Targeting",
            "description": "Кластеризация пользователей по транзакционному поведению. "
                           "TF-IDF по 35 категориям покупок → 6-мерный вектор → доминирующий кластер.",
        },
        {
            "name": "System",
            "description": "Проверка состояния сервиса.",
        },
    ],
)


# ── Predict ──────────────────────────────────────────────────────────────────

class PredictRequest(BaseModel):
    state: dict = Field(
        ...,
        description="Полное состояние игры Triple Triad",
        json_schema_extra={"example": {
            "board": [[None, None, None], [None, None, None], [None, None, None]],
            "player1_id": 1,
            "player2_id": 2,
            "player1_hand": [
                {"card_id": 101, "top": 5, "right": 3, "bottom": 8, "left": 2},
            ],
            "player2_hand": [
                {"card_id": 201, "top": 7, "right": 6, "bottom": 4, "left": 9},
                {"card_id": 202, "top": 3, "right": 8, "bottom": 5, "left": 7},
            ],
            "current_turn": 2,
            "move_number": 0,
            "finished": False,
        }},
    )
    bot_player_id: int = Field(
        ...,
        description="ID игрока, за которого играет бот (1 или 2)",
        json_schema_extra={"example": 2},
    )


class PredictResponse(BaseModel):
    card_id: int = Field(..., description="ID карты для розыгрыша", json_schema_extra={"example": 202})
    row: int = Field(..., description="Строка на поле (0–2)", ge=0, le=2, json_schema_extra={"example": 0})
    col: int = Field(..., description="Столбец на поле (0–2)", ge=0, le=2, json_schema_extra={"example": 0})


@app.post(
    "/predict",
    response_model=PredictResponse | None,
    tags=["Bot"],
    summary="Предсказать лучший ход бота",
    description=(
        "Принимает полное состояние игры и ID бота-игрока. "
        "Нейросеть (MLP 91→64→32→1) оценивает все допустимые ходы и возвращает лучший.\n\n"
        "**Fallback chain:** если нейросеть недоступна — greedy эвристика, затем случайный ход.\n\n"
        "**Время ответа:** ~1–5 мс."
    ),
    responses={
        200: {
            "description": "Лучший ход бота",
            "content": {"application/json": {"example": {"card_id": 202, "row": 0, "col": 0}}},
        },
    },
)
async def predict_move(body: PredictRequest) -> PredictResponse | None:
    move = await asyncio.to_thread(predict, body.state, body.bot_player_id)
    if move is None:
        return None
    return PredictResponse(**move)


# ── Targeting ────────────────────────────────────────────────────────────────

def _query_one(sql: str, params: list):
    con = duckdb.connect(TARGETING_DB, read_only=True)
    try:
        row = con.execute(sql, params).fetchone()
    finally:
        con.close()
    return row


def _query_vector(party_rk: int) -> tuple[dict, bool]:
    """Synchronous helper — runs in thread pool to avoid blocking the event loop."""
    con = duckdb.connect(TARGETING_DB, read_only=True)
    try:
        cols = [
            desc[0]
            for desc in con.execute("SELECT * FROM user_vectors LIMIT 0").description
        ]
        row = con.execute(
            "SELECT * FROM user_vectors WHERE party_rk = ?", [party_rk]
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return {}, False
    vector = {cols[i]: row[i] for i in range(1, len(cols))}
    return vector, True


@app.get(
    "/cluster",
    tags=["Targeting"],
    summary="Получить кластер пользователя",
    description=(
        "Возвращает доминирующий кластер пользователя по его `party_rk`.\n\n"
        "**6 кластеров:** household_and_routine, travel_and_discovery, "
        "mobility_and_auto, health_wellness_and_style, leisure_and_growth, "
        "finance_and_administrative."
    ),
    responses={
        200: {
            "description": "Кластер пользователя",
            "content": {"application/json": {"example": {"party_rk": 279106, "cluster": "leisure_and_growth"}}},
        },
        404: {"description": "Пользователь не найден в targeting.duckdb"},
    },
)
async def get_cluster(
    party_rk: int = Query(..., description="Уникальный идентификатор клиента", example=279106),
):
    row = await asyncio.to_thread(
        _query_one, "SELECT cluster FROM user_clusters WHERE party_rk = ?", [party_rk]
    )
    if row is None:
        raise HTTPException(404, detail="User not found")
    return {"party_rk": party_rk, "cluster": row[0]}


@app.get(
    "/vector",
    tags=["Targeting"],
    summary="Получить TF-IDF вектор пользователя",
    description=(
        "Возвращает 6-мерный TF-IDF вектор пользователя (по одному значению на кластер).\n\n"
        "Вектор строится на основе транзакций клиента: TF (доля категории) × IDF (информативность)."
    ),
    responses={
        200: {
            "description": "TF-IDF вектор пользователя",
            "content": {"application/json": {"example": {
                "party_rk": 279106,
                "vector": {
                    "household_and_routine": 0.312,
                    "travel_and_discovery": 0.045,
                    "mobility_and_auto": 0.198,
                    "health_wellness_and_style": 0.156,
                    "leisure_and_growth": 0.234,
                    "finance_and_administrative": 0.089,
                },
            }}},
        },
        404: {"description": "Пользователь не найден в targeting.duckdb"},
    },
)
async def get_vector(
    party_rk: int = Query(..., description="Уникальный идентификатор клиента", example=279106),
):
    vector, found = await asyncio.to_thread(_query_vector, party_rk)
    if not found:
        raise HTTPException(404, detail="User not found")
    return {"party_rk": party_rk, "vector": vector}


# ── Health ───────────────────────────────────────────────────────────────────

@app.get(
    "/health",
    tags=["System"],
    summary="Проверка здоровья сервиса",
    description="Возвращает `{\"status\": \"ok\"}` если сервис работает.",
    responses={200: {"content": {"application/json": {"example": {"status": "ok"}}}}},
)
async def health() -> dict:
    return {"status": "ok"}
