from pydantic_settings import BaseSettings,SettingsConfigDict
class Settings(BaseSettings):
    database_url:str="postgresql+asyncpg://postgres:postgres@localhost:5432/interop"
    redis_url:str="redis://localhost:6379/0"
    admin_api_key:str="change-me"
    environment:str="local"
    a2a_shared_secret:str="local-dev-secret"
    model_config=SettingsConfigDict(env_file=".env",extra="ignore")
settings=Settings()
