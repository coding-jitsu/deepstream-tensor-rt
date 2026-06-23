import json
import os
import requests
import logging
from dataclasses import dataclass, field
from secret_resolver import resolve_secrets
from dataclasses import dataclass, field, is_dataclass

logger = logging.getLogger(__name__)


@dataclass
class CameraAuthConfig:
    username: str = ""
    password: str = ""


@dataclass
class RedisConfig:
    host: str = "localhost"
    port: int = 6379
    username: str = "default"
    password: str = ""
    useSSL: bool = False
    verifySSL: bool = False


@dataclass
class AppConfig:
    camera: CameraAuthConfig = field(default_factory=CameraAuthConfig)
    redis: RedisConfig = field(default_factory=RedisConfig)
    fps: int = 5
    numberOfCameraConnections: int = 1
    useGPU: bool = False
    useDebugLogging: bool = False
    batchProcessorSize: int = 32
    useSingleStreamProcessors: bool = False

    def expand_dotted_keys(self, flat_dict):
        result = {}
        for key, value in flat_dict.items():
            parts = key.split(".")
            d = result
            for part in parts[:-1]:
                d = d.setdefault(part, {})
            d[parts[-1]] = value
        return result
    # ----------------------------
    # Deep merge
    # ----------------------------
    def _deep_update(self, updates: dict):
        for key, value in updates.items():
            if not hasattr(self, key):
                continue

            current = getattr(self, key)

            if is_dataclass(current) and isinstance(value, dict):
                # recurse into nested dataclass
                for k, v in value.items():
                    if hasattr(current, k):
                        sub_current = getattr(current, k)
                        if is_dataclass(sub_current) and isinstance(v, dict):
                            sub_current._deep_update(v)  # recurse if sub dataclass
                        else:
                            setattr(current, k, v)
                    else:
                        setattr(current, k, v)

            elif isinstance(current, dict) and isinstance(value, dict):
                current.update(value)

            else:
                setattr(self, key, value)

    
    # ----------------------------
    # Load
    # ----------------------------
    @classmethod
    def load(cls):
        env = (os.environ.get("SOLUTION_ENV") or "local").lower()

        with open(f"config.{env}.json", "r") as f:
            base_dict = json.load(f)

        config = cls(**base_dict)

        config_url = os.environ.get("CONFIG_SERVER_URL")

        if config_url:
            try:
                res = requests.get(f"{config_url}/cctv-video-service/{env}", timeout=5)
                res.raise_for_status()
                override = res.json()
                # flatten propertySources
                override_sources = {}
                for ps in override.get("propertySources", []):
                    source = ps.get("source", {})
                    override_sources.update(source)

                logger.debug(f"Flattened override:{override_sources}")
                expanded = config.expand_dotted_keys(override_sources)
                logger.debug(f"Expanded override:{expanded}")

                config._deep_update(expanded)

            except Exception as e:
                logger.warning(f"App config override failed: {e}")

        # 🔥 Resolve secrets path
        secrets_dir = os.environ.get("SOLUTION_SECRET_DIR")
        if secrets_dir:
            resolve_secrets(config, secrets_dir)

        return config