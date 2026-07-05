from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://aiboats:aiboats@localhost:5432/aiboats"

    # Security
    secret_key: str = "change-me-in-production"

    # WhatsApp
    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    whatsapp_verify_token: str = "boats-verify-token"
    whatsapp_business_account_id: str = ""

    # Anthropic
    anthropic_api_key: str = ""

    # PayPal
    paypal_client_id: str = ""
    paypal_client_secret: str = ""
    paypal_mode: str = "sandbox"  # "sandbox" or "live"

    # Telegram
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = "boats-tg-secret"

    # App
    base_url: str = "http://localhost:8000"
    debug: bool = False
    option_expiry_hours: int = 24


settings = Settings()
