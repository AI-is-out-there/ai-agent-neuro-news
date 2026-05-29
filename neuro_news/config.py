import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_chat_id: str
    ncbi_email: str
    pubmed_days_back: int
    pubmed_max_results: int
    openai_api_key: str | None
    openai_model: str
    state_file: str

    @classmethod
    def from_env(cls, *, require_telegram: bool = True) -> "Settings":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if require_telegram and (not token or not chat_id):
            raise ValueError(
                "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env (see .env.example)"
            )

        return cls(
            telegram_bot_token=token,
            telegram_chat_id=chat_id,
            ncbi_email=os.getenv("NCBI_EMAIL", "").strip() or "neuro-news@localhost",
            pubmed_days_back=int(os.getenv("PUBMED_DAYS_BACK", "7")),
            pubmed_max_results=int(os.getenv("PUBMED_MAX_RESULTS", "10")),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip() or None,
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            state_file=os.getenv("STATE_FILE", ".published_pmids.json"),
        )
