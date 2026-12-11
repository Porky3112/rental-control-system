from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "Control de Alquileres"
    environment: str = "development"
    secret_key: str = "unsafe-development-key-change-me"
    database_url: str = "postgresql+asyncpg://alquileres:alquileres@localhost:5432/alquileres"
    access_token_minutes: int = 60
    upload_dir: str = "storage/uploads"
    receipt_dir: str = "storage/receipts"
    public_base_url: str = "http://127.0.0.1:8000"
    bootstrap_admin_email: str = "admin@example.com"
    bootstrap_admin_password: str = "ChangeThisPassword123!"
    imap_host: str = ""
    imap_port: int = 993
    imap_username: str = ""
    imap_password: str = ""
    imap_folder: str = "INBOX"
    imap_poll_seconds: int = 60
    imap_allowed_senders: str = ""
    email_smtp_host: str = ""
    email_smtp_port: int = 587
    email_smtp_username: str = ""
    email_smtp_password: str = ""
    whatsapp_provider_url: str = ""
    whatsapp_provider_token: str = ""

    @property
    def allowed_senders(self) -> set[str]:
        return {x.strip().lower() for x in self.imap_allowed_senders.split(",") if x.strip()}

settings = Settings()
