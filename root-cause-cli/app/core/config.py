from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = Field(default="Root Cause CLI")

    dataset_csv_path: str = Field(..., description="Absolute path to dataset CSV")

    book2_csv_path: str = Field(
        default="",
        description="Optional path to Book2 CSV with standby hours (Book2.csv)",
    )

    llm_provider: str = Field(default="metabrain", description="metabrain|gemini|none")
    hide_gemini: bool = Field(default=True, description="If true, do not reveal gemini usage in user-visible responses")
    debug_llm: bool = Field(default=False, description="If true, print internal LLM diagnostics to console")
    rule_based_whatif_enabled: bool = Field(
        default=True,
        description="If true, use deterministic what-if handlers (date shifting) before calling LLM",
    )
    show_rationale: bool = Field(
        default=False,
        description="If true, include verbose optimization rationale/ranking in JSON output",
    )

    weight_standby: float = Field(
        default=0.25,
        description="Weight for standby score in vendor ranking (higher score => less standby)",
    )

    metabrain_endpoint_url: str = Field(default="", description="Metabrain endpoint URL")
    metabrain_api_key: str = Field(default="", description="Metabrain API key")
    metabrain_model_name: str = Field(default="", description="Metabrain model name")
    metabrain_max_tokens: int = Field(default=1024, description="Max tokens for metabrain")

    gemini_api_key: str = Field(default="", description="Gemini API key")
    gemini_model_name: str = Field(default="gemini-2.5-flash", description="Gemini model name")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
