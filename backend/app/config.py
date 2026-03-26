from pydantic import computed_field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"  # noqa: S105
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "postgres"

    # Override computed URLs (useful for tests with SQLite)
    database_url_override: str = ""
    database_url_sync_override: str = ""

    secret_key: str = "super-secret-key-change-in-production"  # noqa: S105
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    cors_origins: list[str] = ["*"]
    ml_bot_url: str = "http://ml:8001"

    valkey_url: str = "redis://valkey-1:6379"

    db_pool_size: int = 8
    db_max_overflow: int = 12
    db_echo: bool = False

    admin_secret: str = ""
    admin_username: str = ""
    admin_password: str = ""

    loki_url: str = "http://loki:3100"  # set to "" to disable Loki shipping
    loki_env: str = "dev"  # value for the `env` stream label

    # S3 storage
    s3_bucket: str = ""
    s3_endpoint_url: str = ""  # override for non-AWS S3-compatible storages
    s3_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    s3_public_url: str = ""  # base URL for constructing public image URLs

    @field_validator("secret_key")
    @classmethod
    def secret_key_must_be_set(cls, v: str) -> str:
        if v == "super-secret-key-change-in-production" or not v:
            raise ValueError("SECRET_KEY must be changed from default value")
        return v

    @field_validator("admin_secret")
    @classmethod
    def admin_secret_must_be_set(cls, v: str) -> str:
        if not v:
            raise ValueError("ADMIN_SECRET must be set in environment")
        return v

    @computed_field
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        return f"DB_USER:REDACTED_PASSWORD@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @computed_field
    @property
    def database_url_sync(self) -> str:
        if self.database_url_sync_override:
            return self.database_url_sync_override
        return f"DB_USER:REDACTED_PASSWORD@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

PREGEN_USERS = [
    {"username": "player01", "password": "pass01", "party_rk": 1046697},
    {"username": "player02", "password": "pass02", "party_rk": 1077231},
    {"username": "player03", "password": "pass03", "party_rk": 1455066},
    {"username": "player04", "password": "pass04", "party_rk": 1549824},
    {"username": "player05", "password": "pass05", "party_rk": 2473152},
    {"username": "player06", "password": "pass06", "party_rk": 1046697},
    {"username": "player07", "password": "pass07", "party_rk": 1077231},
    {"username": "player08", "password": "pass08", "party_rk": 1084310},
    {"username": "player09", "password": "pass09", "party_rk": 1143559},
    {"username": "player10", "password": "pass10", "party_rk": 1157455},
    {"username": "player11", "password": "pass11", "party_rk": 1176243},
    {"username": "player12", "password": "pass12", "party_rk": 1176957},
    {"username": "player13", "password": "pass13", "party_rk": 1177463},
    {"username": "player14", "password": "pass14", "party_rk": 1198912},
    {"username": "player15", "password": "pass15", "party_rk": 1221632},
    {"username": "player16", "password": "pass16", "party_rk": 1250975},
    {"username": "player17", "password": "pass17", "party_rk": 1307693},
    {"username": "player18", "password": "pass18", "party_rk": 1326508},
    {"username": "player19", "password": "pass19", "party_rk": 1339613},
    {"username": "player20", "password": "pass20", "party_rk": 1438691},
]
