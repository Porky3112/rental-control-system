from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "Control de Alquileres"
    environment: str = "development"
    secret_key: SecretStr = SecretStr("unsafe-development-key-change-me")
    database_url: str = "postgresql+asyncpg://alquileres:alquileres@localhost:5432/alquileres"
    access_token_minutes: int = Field(default=60, ge=5, le=1440)
    upload_dir: str = "storage/uploads"
    receipt_dir: str = "storage/receipts"
    contract_dir: str = "storage/contracts"
    public_base_url: str = "http://127.0.0.1:8000"
    bootstrap_admin_email: str = "admin@example.com"
    bootstrap_admin_password: SecretStr = SecretStr("ChangeThisPassword123!")
    messaging_relay_url: str = ""
    messaging_relay_token: SecretStr = SecretStr("")
    imap_host: str = ""
    imap_port: int = Field(default=993, ge=1, le=65535)
    imap_username: str = ""
    imap_password: SecretStr = SecretStr("")
    imap_folder: str = "INBOX"
    imap_poll_seconds: int = Field(default=60, ge=30, le=86400)
    imap_allowed_senders: str = ""
    imap_trusted_authserv_id: str = ""
    email_smtp_host: str = ""
    email_smtp_port: int = Field(default=587, ge=1, le=65535)
    email_smtp_username: str = ""
    email_smtp_password: SecretStr = SecretStr("")
    email_from_address: str = ""
    email_smtp_use_ssl: bool = False
    email_poll_seconds: int = Field(default=30, ge=10, le=3600)
    whatsapp_provider_url: str = ""
    whatsapp_provider_token: SecretStr = SecretStr("")

    @property
    def allowed_senders(self) -> set[str]:
        return {item.strip().lower() for item in self.imap_allowed_senders.split(",") if item.strip()}

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.environment.lower() in {"production", "prod"}:
            if len(self.secret_key.get_secret_value()) < 32 or self.secret_key.get_secret_value() == "unsafe-development-key-change-me":
                raise ValueError("SECRET_KEY debe tener al menos 32 caracteres aleatorios en producción")
            if self.bootstrap_admin_password.get_secret_value() == "ChangeThisPassword123!":
                raise ValueError("Cambie BOOTSTRAP_ADMIN_PASSWORD antes de iniciar en producción")
        return self


settings = Settings()
