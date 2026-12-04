from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MELANATED_", extra="ignore")

    app_name: str = "Vision.AI"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    max_image_bytes: int = 8 * 1024 * 1024
    allowed_content_types: tuple[str, ...] = (
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/octet-stream",
    )
    africa_dataset_enabled: bool = True
    africa_knn_k: int = 15
    offline: bool = True
    push_token: str = ""
    analyze_rate_limit: int = 20
    analyze_rate_window_s: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
