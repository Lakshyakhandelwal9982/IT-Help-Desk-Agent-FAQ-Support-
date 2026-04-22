from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://itchatbot:itchatbot_dev@localhost:5432/itchatbot"
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    ANTHROPIC_API_KEY: str = ""
    VOYAGE_API_KEY: str = ""
    EMBEDDING_MODEL: str = "voyage-3"
    EMBEDDING_DIMENSION: int = 1024
    CONFIDENCE_THRESHOLD: float = 0.50
    MAX_RETRIEVED_CHUNKS: int = 5

    # OpenRouter support: set LLM_BASE_URL to use OpenRouter instead of Anthropic directly
    LLM_BASE_URL: str = "https://api.anthropic.com"
    LLM_MODEL: str = "claude-sonnet-4-6"

    ENVIRONMENT: str = "development"

    # Microsoft Teams Bot Integration
    TEAMS_APP_ID: str = ""
    TEAMS_APP_PASSWORD: str = ""
    TEAMS_APP_TENANT_ID: str = ""
    TEAMS_APP_TYPE: str = "SingleTenant"

    # Azure Speech Services (voice pipeline)
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = "centralindia"
    AZURE_SPEECH_VOICE: str = "en-IN-NeerjaNeural"  # Warm Indian-English female voice

    # Shared secret the .NET calling bot uses to authenticate against /api/voice/call-turn
    VOICE_BRIDGE_SECRET: str = ""

    # Azure TTS Avatar (needs a Speech resource in a supported region — southeastasia)
    AZURE_AVATAR_SPEECH_KEY: str = ""
    AZURE_AVATAR_SPEECH_REGION: str = "southeastasia"

    # Azure Communication Services (for Teams meeting interop)
    ACS_CONNECTION_STRING: str = ""
    ACS_ENDPOINT: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
