import json
import os
import webbrowser
from pathlib import Path

import keyring
import minecraft_launcher_lib


SERVICE_NAME = "EXPOSED-LAUNCHER"
DEFAULT_REDIRECT_URI = "http://localhost:8765/callback"


def account_store_path():
    root = Path(os.environ.get("APPDATA", Path.home() / ".config"))
    directory = root / "EXPOSED-LAUNCHER"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "accounts.json"


def load_accounts():
    path = account_store_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Не удалось прочитать аккаунты: {error}") from error
    if not isinstance(data, list):
        raise ValueError("Файл аккаунтов повреждён.")
    return data


def _save_accounts(accounts):
    path = account_store_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(accounts, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def microsoft_login(client_id, redirect_uri=DEFAULT_REDIRECT_URI):
    """Secure Microsoft OAuth login. User pastes the redirect URL after browser sign-in."""
    if not client_id or not client_id.strip():
        raise ValueError("Сначала укажите Microsoft Client ID в config/microsoft.json.")

    microsoft = minecraft_launcher_lib.microsoft_account
    login_url, state, verifier = microsoft.get_secure_login_data(
        client_id.strip(), redirect_uri
    )
    webbrowser.open(login_url)

    from PySide6.QtWidgets import QInputDialog

    callback_url, accepted = QInputDialog.getText(
        None,
        "Вход Microsoft",
        "После входа скопируйте полный адрес из браузера и вставьте сюда:",
    )
    if not accepted or not callback_url.strip():
        raise ValueError("Вход Microsoft отменён.")

    auth_code = microsoft.parse_auth_code_url(callback_url.strip(), state)
    login_data = microsoft.complete_login(
        client_id.strip(), None, redirect_uri, auth_code, verifier
    )

    account_id = login_data["id"]
    keyring.set_password(SERVICE_NAME, account_id, login_data["refresh_token"])

    accounts = load_accounts()
    accounts = [item for item in accounts if item.get("id") != account_id]
    accounts.append({
        "id": account_id,
        "name": login_data["name"],
        "type": "microsoft",
    })
    _save_accounts(accounts)
    return login_data


def get_saved_account(account_id, client_id, redirect_uri=DEFAULT_REDIRECT_URI):
    refresh_token = keyring.get_password(SERVICE_NAME, account_id)
    if not refresh_token:
        raise ValueError("Сохранённый токен не найден. Войдите в аккаунт заново.")

    login_data = minecraft_launcher_lib.microsoft_account.complete_refresh(
        client_id, None, None, refresh_token
    )
    keyring.set_password(SERVICE_NAME, account_id, login_data["refresh_token"])
    return login_data
