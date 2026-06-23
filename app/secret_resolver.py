import os


def resolve_secrets(obj, secrets_dir):
    # --- dict ---
    if isinstance(obj, dict):
        return {k: resolve_secrets(v, secrets_dir) for k, v in obj.items()}

    # --- list ---
    elif isinstance(obj, list):
        return [resolve_secrets(v, secrets_dir) for v in obj]

    # --- dataclass / object ---
    elif hasattr(obj, "__dict__"):
        for attr, value in vars(obj).items():
            setattr(obj, attr, resolve_secrets(value, secrets_dir))
        return obj

    # --- secret string ---
    elif isinstance(obj, str) and obj.startswith("{secret::") and obj.endswith("}"):
        secret_key = obj[len("{secret::"):-1]
        secret_path = os.path.join(secrets_dir, secret_key)

        if not os.path.isfile(secret_path):
            raise FileNotFoundError(f"Secret not found: {secret_key}")

        with open(secret_path, "r") as f:
            return f.read().strip()

    return obj