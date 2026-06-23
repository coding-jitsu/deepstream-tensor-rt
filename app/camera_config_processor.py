import json
import os
import requests
import logging
from secret_resolver import resolve_secrets
from collections import defaultdict

logger = logging.getLogger(__name__)


def unflatten(flat_dict):
    """
    Convert flat keys like 'document[0].cameras[1].camera_id' to nested dict/list.
    """
    result = {}
    for key, value in flat_dict.items():
        parts = key.replace("]", "").split(".")
        current = result
        for i, part in enumerate(parts):
            if "[" in part:
                k, idx = part.split("[")
                idx = int(idx)
                if k not in current:
                    current[k] = []
                while len(current[k]) <= idx:
                    current[k].append({})
                if i == len(parts) - 1:
                    current[k][idx] = value
                else:
                    current = current[k][idx]
            else:
                if i == len(parts) - 1:
                    current[part] = value
                else:
                    if part not in current:
                        current[part] = {}
                    current = current[part]
    return result


class CameraConfig:

    def __init__(self, data):
        self.data = data  # list of branches

    @classmethod
    def load(cls):
        env = (os.environ.get("SOLUTION_ENV") or "local").lower()

        # Load local file
        try:
            with open(f"camera_config.{env}.json", "r") as f:
                base_config = f.read()
        except FileNotFoundError:
            base_config = None

        # Override from config server
        config_url = os.environ.get("CONFIG_SERVER_URL")
        merged = []

        if config_url:
            try:
                res = requests.get(f"{config_url}/camera_config/{env}", timeout=5)
                res.raise_for_status()
                resp_json = res.json()
                merged_source = {}

                for source in resp_json.get("propertySources", []):
                    merged_source.update(source.get("source", {}))

                # Unflatten the camera list structure
                unflattened = unflatten(merged_source)
                merged = unflattened.get("document", [])

            except Exception as e:
                logger.warning(f"Camera config override failed: {e}")

        # Fallback to local file if config server not available
        if not merged and base_config:
            merged = json.loads(base_config)

        # 🔥 Resolve secrets
        secrets_dir = os.environ.get("SOLUTION_SECRET_DIR")
        if secrets_dir:
            merged = resolve_secrets(merged, secrets_dir)

        return cls(merged)

    # ----------------------------
    # Convenience helpers
    # ----------------------------
    def get_branches(self):
        return self.data

    def get_all_cameras(self):
        for branch in self.data:
            for cam in branch.get("cameras", []):
                yield branch["branch_code"], cam