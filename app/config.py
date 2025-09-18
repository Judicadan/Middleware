from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    app_env: str = "dev"
    app_name: str = "MicrofinanceMiddleware"
    app_secret_key: str

    postgres_host: str
    postgres_port: int = 5432
    postgres_db: str
    postgres_user: str
    postgres_password: str

    oauth2_client_id: str
    oauth2_client_secret: str
    token_expire_seconds: int = 3600

    tls_cert_path: Optional[str] = None
    tls_key_path: Optional[str] = None

    retry_max_attempts: int = 6
    retry_base_delay_seconds: int = 5
    retry_ttl_seconds: int = 1800

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

        # SMTP / notifications
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_starttls: bool = True
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_sender: str | None = "no-reply@middleware.local"

        # --- HMAC signature (banque -> middleware) ---
    hmac_required: bool = True  # exiger la signature (met à False en dev si besoin)
    signature_allowed_drift_seconds: int = 300  # fenêtre +/- 5 min
    signature_header_client_id: str = "x-client-id"
    signature_header_timestamp: str = "x-timestamp"
    signature_header_content_sha256: str = "x-content-sha256"
    signature_header_signature: str = "x-signature"
    signature_header_key_id: str = "x-key-id"   # identifiant de clé (rotation)
    redis_url: str | None = None

        # Dans class Settings(...)
    admin_secret: str | None = None  # jeton d'admin émis via /auth/admin-token

    admin_password_hash: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",   # on peut le garder strict
    )


settings = Settings()


