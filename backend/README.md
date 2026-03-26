# Backend  T-Triad

https://example.com/utils/pgadmin/
admin@admin.com admin

https://example.com/utils/grafana
admin supersecret

https://example.com/console/
admin 9dWoCM6Ghz

https://example.com/utils/admin/
admin 9dWoCM

https://example.com/utils/docs

https://example.com/utils/docs/ml


## Архитектура

```mermaid
flowchart TD
    User(["T-Bank User"])
    nginx["nginx :80/:443 - reverse proxy"]

    subgraph Application
        backend["backend :8000 - FastAPI + Socket.IO"]
        ml["ml :8001 — FastAPI + DuckDB"]
    end

    subgraph Data
        db[("PostgreSQL")]
        valkey[("Valkey x6")]
        s3[("S3")]
    end

    User --> |"HTTP / HTTPS / WebSocket"| nginx
    nginx --> |"/api/v1/* /ws/*"| backend
    nginx --> |"/ml/*"| ml
    backend --> |"SQLAlchemy"| db
    backend --> |"pub/sub"| valkey
    backend --> |"boto3"| s3
    backend --> |"HTTP"| ml
```

**Основные сервисы backend:**

| Сервис | Файл | Ответственность |
|---|---|---|
| Auth | `services/auth.py` | JWT, auto-create player по `party_rk` |
| Game | `services/game.py` | Движок Triple Triad: валидация, захваты, каскады |
| Matchmaking | `services/matchmaking.py` | Очередь с Elo-окном, fallback на бота |
| Season | `services/season.py` | Авто-ролловер сезонов, лиги |
| Shop | `services/shop.py` | Паки карт, растворение |
| ML Client | `services/ml_client.py` | Запросы к ML-сервису, fallback на greedy |
| Path of Glory | `services/path_of_glory.py` | Награды по кластерам пользователей |

Реалтайм (матч, очередь, уведомления) - **Socket.IO** поверх ASGI.

---

## Модель данных

Полная SQL-схема - в PgAdmin

**Ключевые сущности:**

```mermaid
erDiagram
    players {
        uuid   id         PK
        string party_rk   UK
        int    rating
        int    currency
        string league
    }
    cards {
        string id         PK
        int    power_top
        int    power_right
        int    power_bottom
        int    power_left
        enum   rarity
        enum   category
        bool   is_promo
    }
    matches {
        uuid   id         PK
        uuid   player1_id FK
        uuid   player2_id FK
        enum   status
        enum   type
        jsonb  board_state
    }
    seasons {
        int    id         PK
        bool   is_active
    }
    cluster_rewards {
        int    id         PK
        string cluster
        int    rating_threshold
        bool   is_active
    }

    players     ||--o{  user_cards              : "владеет"
    cards       ||--o{  user_cards              : "экземпляр"
    players     ||--o{  decks                   : "создаёт"
    decks       ||--o{  deck_cards              : "содержит"
    user_cards  ||--o{  deck_cards              : "включена в"
    players     ||--o{  matches                 : "участвует"
    matches     ||--o{  match_moves             : "фиксирует"
    players     ||--o{  player_season_history   : "история"
    seasons     ||--o{  player_season_history   : "за сезон"
    players     ||--o{  friendships             : "дружит"
    players     ||--o{  friend_requests         : "отправляет"
    players     ||--o{  friend_challenges       : "вызывает"
    cluster_rewards ||--o{ player_path_rewards  : "разблокирует"
    players     ||--o{  player_path_rewards     : "прогресс"
```

**Конфигурационные синглтоны** (управляются через Admin API):
`shop_config`, `rating_config`, `matchmaking_config`, `bot_config`

**Ключевые enum-поля:**

- `Match.status`: `WAITING -> IN_PROGRESS → FINISHED / ABANDONED`
- `Match.type`: `RANKED | BOT | FRIENDLY`
- `Card.rarity`: `COMMON | RARE | EPIC | LEGENDARY`
- `Card.category`: категории банковских продуктов (DEPOSIT, CREDIT, …)

---

## Переходы состояний

**Матч:**
```
[WAITING] -> match found -> [IN_PROGRESS] -> all 9 cells filled -> [FINISHED]
                                          \--> disconnect -> [ABANDONED]
```

**Matchmaking (Socket.IO):**
```
client: search_match
  \ 
     server: searching
       \
           server: match_found  (оба игрока готовы)
            или
           server: bot_match_created  (качество < 30% после расширения окна)
```

**Игровой цикл:**
```
client: make_move  ->  server: move_result (broadcast)
                   ->  server: match_finished (broadcast, когда поле заполнено)
```

**Захват-каскад (Cascade):** при размещении карты рекурсивно перекрашиваются соседние карты, чей показатель слабее, пока цепочка не прервётся. `combo_count` в `match_moves` фиксирует глубину.

**Friend Request / Challenge:**
```
PENDING -> ACCEPTED / DECLINED / CANCELED / EXPIRED
```
При `ACCEPTED` для challenge автоматически создаётся матч.

**Сезон:**
```
[активный] - end_date -> авто-ролловер -> [история] + [новый сезон]
```
Background-задача проверяет каждые 60 с; при завершении фиксирует рейтинги игроков и создаёт новый сезон.

---

## API и Swagger

- **Swagger UI:** `http://<host>/docs`
- **ReDoc:** `http://<host>/redoc`
- **OpenAPI JSON:** `http://<host>/openapi.json`
- **Спецификация эндпоинтов:** [`docs/MVPv2/endpoints.md`](../docs/MVPv2/endpoints.md)
- **WebSocket API:** [`docs/MVPv2/websockets.md`](../docs/MVPv2/websockets.md)

Все REST-эндпоинты под префиксом `/api/v1/`. Аутентификация: `Authorization: Bearer <jwt>`.

---

## Основной сценарий

> Полный пошаговый разбор с мутациями БД: [`docs/MVPv2/user-path.md`](../docs/MVPv2/user-path.md)

**Краткий happy-path:**

1. **Логин** `POST /api/v1/auth/login` -> `party_rk` -> создаётся профиль + 5 стартовых карт + JWT.
2. **Профиль** `GET /api/v1/auth/me` - рейтинг, лига, колода.
3. **Экосистема** `POST /api/v1/ecosystem/claim` — пользователь совершил банковскую операцию -> выдача карты соответствующей категории.
4. **Колода** `PUT /api/v1/decks/{id}` - формирование колоды (ровно 5 карт).
5. **Поиск матча** WS `search_match` -> `match_found` - матчмейкинг или бот-матч.
6. **Игра** WS `make_move` -> `move_result` 9 ходов.
7. **Финиш** WS `match_finished` - обновление рейтинга, статистики, прогресса Path of Glory.
8. **Лидерборд** `GET /api/v1/leaderboard` - топ по рейтингу текущего сезона.

---

## Тестирование

### Unit / интеграционные тесты (`backend/tests/`, 277 кейсов)

БД: SQLite + fakeredis — без внешних зависимостей.

```bash
cd backend && pip install -r requirements-test.txt && pytest tests/ -v
```

**Что покрыто:** полный жизненный цикл игрока (логин → стартовые карты → колода → матч → рейтинг); движок игры (захваты, каскады, правило строгого `>`); Elo-пересчёт и его zero-sum свойство; матчмейкинг (расширение окна, защита новичков, крайние рейтинги); Socket.IO (коннект/дисконнект, очередь, ходы, сдача, фолбэк на бота); магазин (гача, баланс, 402/409); сезоны и лиги; Path of Glory по кластерам; соцграф (запросы, вызовы, каскадное удаление).

### E2E тесты (`e2e/`, 6 сценариев)

Запускаются против реального backend через `docker-compose.e2e.yml`. Используют HTTP + Socket.IO одновременно.

```bash
docker compose -f docker-compose.yml -f docker-compose.e2e.yml up --abort-on-container-exit e2e-tests
```

| Сценарий | Файл |
| --- | --- |
| Логин создаёт профиль, повторный логин идемпотентен | `test_auth.py` |
| Полный матч с ботом (9 ходов, `match_finished`) | `test_bot_match.py` |
| Полный PvP матч двух клиентов через одну очередь | `test_pvp_match.py` |
| HTTP-флоу заявок в друзья + проверка списка | `test_friends.py` |
| Socket-вызов друга → оба получают `friend_match_found` | `test_friends.py` |

---

## Авторизация

- **Игроки:** JWT HS256, TTL 7 дней. Логин по `party_rk` (ID банковского пользователя, сейчас пресозданы и зашиты под логин и пароль для удобства, при интеграции в экосистему этого не требуется).
- **Socket.IO:** токен передаётся в query-параметре `?token=<jwt>` при коннекте.
- **Администраторы:** отдельный JWT, логин `POST /api/v1/admin/auth/login`. Управляют картами, конфигами, сезонами, ботом.

---

## Внешние интеграции

**ML-сервис**:

- `POST /predict` - оптимальный ход бота (нейросеть, модель `model_1000_300.pkl`)
- `GET /cluster?party_rk=...` - кластер пользователя для Path of Glory
- Источник данных: `bd/targeting.duckdb` (таргетинговые векторы транзакций)
- При недоступности - fallback на локальный greedy-алгоритм
- Алгоритм можно переключить через Admin API: `PATCH /api/v1/admin/bot/config`

**Банковская экосистема:**
`party_rk` — сквозной идентификатор пользователя. Категории карт (`DEPOSIT`, `CREDIT`, `INVESTMENT`, …) и кластеры пользователей (`travel_and_discovery`, `household_and_routine`, …) отражают реальное банковское поведение.

**S3-хранилище:** изображения карт. Настраивается через `S3_ENDPOINT_URL` (поддерживает S3-совместимые хранилища).

**Мониторинг:** Prometheus (`/metrics`), Loki (структурированные логи).

---