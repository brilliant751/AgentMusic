import os
from dataclasses import dataclass
from functools import lru_cache


def _collect_by_prefix(prefix: str) -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k.startswith(prefix)}


@dataclass(frozen=True)
class Settings:
    database_url: str
    spotify: dict[str, str]
    glm: dict[str, str]
    agnes: dict[str, str]
    session: dict[str, str]

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"),
            spotify=_collect_by_prefix("SPOTIFY_"),
            glm=_collect_by_prefix("GLM_"),
            agnes=_collect_by_prefix("AGNES_"),
            session=_collect_by_prefix("SESSION_"),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
