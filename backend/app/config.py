from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ortam: str = "gelistirme"  # gelistirme | test | uretim

    database_url: str = "postgresql+psycopg://dogruev:dogruev@db:5432/dogruev"
    redis_url: str = "redis://redis:6379/0"

    jwt_secret: str = "degistir-bunu"
    jwt_access_dakika: int = 30
    jwt_refresh_gun: int = 30

    # OTP
    otp_gecerlilik_sn: int = 300
    otp_tekrar_bekleme_sn: int = 60
    otp_max_deneme: int = 5
    sms_saglayici: str = "konsol"  # konsol | http
    sms_http_url: str = ""
    sms_http_token: str = ""
    sms_baslik: str = "DOGRUEV"

    # Dosya depolama (MinIO / S3)
    s3_endpoint: str = "minio:9000"
    s3_public_endpoint: str = "localhost:9000"
    s3_public_secure: bool = False
    s3_secure: bool = False
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "dogruev"
    s3_region: str = "us-east-1"

    # İş kuralları
    m2_tolerans: float = 0.03
    bodrum_esik: float = 0.6
    gunluk_teklif_limiti: int = 10
    teklif_omru_gun: int = 7
    rapor_inceleme_esigi: int = 3
    brut_net_min_oran: float = 1.05
    brut_net_max_oran: float = 1.45

    # Yapay zekâ
    layout_model_yolu: str = ""  # ONNX oda düzeni modeli; boşsa panorama ölçümü kapalı
    degerleme_model_yolu: str = ""  # LightGBM modeli; boşsa emsal yöntemi kullanılır
    # İlan kontrol ajanı. kural: dil modeli yok, bulgular şablonla açıklanır.
    # openai_uyumlu: OpenAI biçimli /chat/completions sunan her servis (Ollama, vLLM, OpenRouter, Anthropic...).
    llm_saglayici: str = "kural"
    llm_url: str = "http://localhost:11434/v1"
    llm_model: str = ""
    llm_anahtar: str = ""
    llm_zaman_asimi_sn: float = 60
    # Hibrit RAG: boşsa yalnızca BM25. Ör. bge-m3 (çok dilli). gomme_url boşsa llm_url kullanılır.
    gomme_model: str = ""
    gomme_url: str = ""

    cors_origins: str = "*"
    celery_eager: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
