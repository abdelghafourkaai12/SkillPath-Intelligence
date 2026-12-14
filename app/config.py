
import os
from dataclasses import dataclass
from pathlib import Path


def _load_project_env() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"

    if not env_file.is_file():
        return

    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(
            key.strip(),
            value.strip().strip("\"'")
        )


_load_project_env()


@dataclass(frozen=True)
class Settings:
    mongo_uri: str = os.getenv(
        "MONGO_URI",
        "mongodb://localhost:27017"
    )

    mongo_database: str = os.getenv(
        "MONGO_DATABASE",
        "formation_recommendation"
    )

    neo4j_uri: str = os.getenv(
        "NEO4J_URI",
        "bolt://localhost:7687"
    )

    neo4j_user: str = os.getenv(
        "NEO4J_USER",
        "neo4j"
    )

    neo4j_password: str = os.getenv(
        "NEO4J_PASSWORD",
        ""
    )

    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))


settings = Settings()
