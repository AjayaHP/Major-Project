import os
import sys
from typing import List
from dotenv import load_dotenv

# Base paths
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BACKEND_DIR)

# Load root .env first, then optional backend .env
root_env_path = os.path.join(ROOT_DIR, ".env")
backend_env_path = os.path.join(BACKEND_DIR, ".env")

if os.path.exists(root_env_path):
    load_dotenv(root_env_path, override=False)
if os.path.exists(backend_env_path):
    load_dotenv(backend_env_path, override=True)

class Settings:
    """Centralized service, port, and security configuration."""
    
    # Service Ports & Hosts
    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "0.0.0.0").strip()
    BACKEND_PORT: int = int(os.getenv("PORT", os.getenv("BACKEND_PORT", "8000")).strip())

    ADMIN_HOST: str = os.getenv("ADMIN_HOST", "0.0.0.0").strip()
    ADMIN_PORT: int = int(os.getenv("ADMIN_PORT", "5173").strip())

    TECHNICIAN_HOST: str = os.getenv("TECHNICIAN_HOST", "0.0.0.0").strip()
    TECHNICIAN_PORT: int = int(os.getenv("TECHNICIAN_PORT", "5174").strip())

    # Database Path & URL
    DB_PATH: str = os.path.join(ROOT_DIR, "rural_connectivity.db")
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}").strip()

    # GenAI Providers
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    LOCAL_LLM_URL: str = os.getenv("LOCAL_LLM_URL", "http://localhost:11434/v1").strip()

    @property
    def CORS_ORIGINS(self) -> List[str]:
        return [
            f"http://localhost:{self.ADMIN_PORT}",
            f"http://127.0.0.1:{self.ADMIN_PORT}",
            f"http://localhost:{self.TECHNICIAN_PORT}",
            f"http://127.0.0.1:{self.TECHNICIAN_PORT}",
            f"http://localhost:{self.BACKEND_PORT}",
            f"http://127.0.0.1:{self.BACKEND_PORT}",
            "http://localhost:3000",
            "http://localhost:3001",
            "*"
        ]

    def summary(self) -> dict:
        return {
            "backend": f"http://{self.BACKEND_HOST}:{self.BACKEND_PORT}",
            "admin_frontend": f"http://localhost:{self.ADMIN_PORT}",
            "technician_frontend": f"http://localhost:{self.TECHNICIAN_PORT}",
            "database_url": self.DATABASE_URL,
            "local_llm_url": self.LOCAL_LLM_URL,
            "cors_origins_count": len(self.CORS_ORIGINS)
        }

settings = Settings()

