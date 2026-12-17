import json
import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from launcher.accounts import get_saved_account, load_accounts, microsoft_login
from launcher.integrity import ExposedGuard
from launcher.minecraft import MinecraftLauncher
from launcher.versions import discover_installed_versions


BASE_DIR = Path(__file__).resolve().parent
GAME_DIR = BASE_DIR / "game"
CONFIG_DIR = BASE_DIR / "config"
MOD_MANIFEST = CONFIG_DIR / "approved_mods.json"
MICROSOFT_CONFIG = CONFIG_DIR / "microsoft.json"


class ExposedLauncher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EXPOSED LAUNCHER")
        self.resize(1050, 760)
        self.setMinimumSize(850, 650)

        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #101018;
                color: white;
                font-family: Segoe UI;
            }
            QLabel#logo {
                color: #a855f7;
                font-size: 34px;
                font-weight: bold;
            }
            QLabel#subtitle { color: #9999aa; font-size: 13px; }
            QFrame#panel {
                background-color: #191925;
                border: 1px solid #343044;
                border-radius: 14px;
            }
            QComboBox, QLineEdit {
                background: #242435;
                border: 1px solid #51416c;
                border-radius: 8px;
                padding: 10px;
                color: white;
                min-height: 20px;
            }
            QPushButton {
                background: #7c3aed;
                border: none;
                border-radius: 9px;
                padding: 10px;
                color: white;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover { background: #9333ea; }
            QPushButton:disabled { background: #444055; }
            QPushButton#play { font-size: 19px; padding: 16px; }
        """)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(13)

        logo = QLabel("EXPOSED")
        logo.setObjectName("logo")
        subtitle = QLabel("MINECRAFT LAUNCHER")
        subtitle.setObjectName("subtitle")
        layout.addWidget(logo)
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")
        form = QVBoxLayout(panel)
        form.setContentsMargins(22, 20, 22, 20)
        form.setSpacing(10)

        heading = QLabel("Настройки игры")
        heading.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        form.addWidget(heading)

        form.addWidget(QLabel("Тип аккаунта"))
        self.account_type = QComboBox()
        self.account_type.addItems(["Офлайн-аккаунт", "Microsoft (лицензия)"])
        self.account_type.currentTextChanged.connect(self.on_account_type_changed)
        form.addWidget(self.account_type)

        self.nickname_label = QLabel("Ник игрока")
        form.addWidget(self.nickname_label)
        self.nickname = QLineEdit()
        self.nickname.setPlaceholderText("3–16 символов: латиница, цифры, _")
        form.addWidget(self.nickname)

        accounts_row = QHBoxLayout()
        self.accounts = QComboBox()
        accounts_row.addWidget(self.accounts, 1)
        self.login_button = QPushButton("Добавить Microsoft")
        self.login_button.clicked.connect(self.add_microsoft_account)
        accounts_row.addWidget(self.login_button)
        form.addLayout(accounts_row)

        form.addWidget(QLabel("Версия / профиль из game/versions"))
        versions_row = QHBoxLayout()
        self.version = QComboBox()
        self.version.setEditable(True)
        versions_row.addWidget(self.version, 1)
        refresh_versions = QPushButton("Обновить")
        refresh_versions.clicked.connect(self.refresh_versions)
        versions_row.addWidget(refresh_versions)
        form.addLayout(versions_row)

        form.addWidget(QLabel("Загрузчик определяется выбранным профилем версии."))
        self.guard = QLabel("EXPOSED GUARD: ОЖИДАЕТ ПРОВЕРКИ")
        self.guard.setStyleSheet("color: #fbbf24; font-weight: bold;")
        form.addWidget(self.guard)

        mods_row = QHBoxLayout()
        scan_button = QPushButton("Проверить моды")
        scan_button.clicked.connect(self.scan_mods)
        mods_row.addWidget(scan_button)
        approve_button = QPushButton("Разрешить мод (.jar)")
        approve_button.clicked.connect(lambda: self.add_mod_to_policy("approved"))
        block_button = QPushButton("Запретить мод (.jar)")
        block_button.clicked.connect(lambda: self.add_mod_to_policy("blocked"))
        mods_row.addWidget(approve_button)
        mods_row.addWidget(block_button)
        form.addLayout(mods_row)

        layout.addWidget(panel)

        self.status = QLabel("Готов к запуску")
        self.status.setStyleSheet("color: #a78bfa;")
        layout.addWidget(self.status)

        self.play = QPushButton("ИГРАТЬ")
        self.play.setObjectName("play")
        self.play.clicked.connect(self.start_game)
        layout.addWidget(self.play)

        self.refresh_accounts()
        self.refresh_versions()
        self.on_account_type_changed(self.account_type.currentText())

    def read_microsoft_config(self):
        if not MICROSOFT_CONFIG.exists():
            raise ValueError("Не найден config/microsoft.json.")
        data = json.loads(MICROSOFT_CONFIG.read_text(encoding="utf-8"))
        client_id = str(data.get("client_id", "")).strip()
        redirect_uri = str(data.get("redirect_uri", "http://localhost:8765/callback")).strip()
        if not client_id:
            raise ValueError(
                "Для Microsoft-входа добавьте Client ID в config/microsoft.json."
            )
        return client_id, redirect_uri

    def refresh_accounts(self):
        self.accounts.clear()
        try:
            for account in load_accounts():
                self.accounts.addItem(
                    f'{account.get("name", "Microsoft")} (Microsoft)',
                    account.get("id"),
                )
        except Exception as error:
            self.status.setText(f"Ошибка списка аккаунтов: {error}")

    def refresh_versions(self):
        current = self.version.currentText().strip()
        self.version.clear()
        installed = discover_installed_versions(GAME_DIR)
        for item in installed:
            self.version.addItem(item["id"])
        if not installed:
            self.version.addItem("1.21.11")
        if current:
            index = self.version.findText(current)
            if index >= 0:
                self.version.setCurrentIndex(index)
            else:
                self.version.setEditText(current)
        self.status.setText(f"Найдено профилей: {len(installed)}")

    def on_account_type_changed(self, account_type):
        microsoft = account_type.startswith("Microsoft")
        self.nickname.setEnabled(not microsoft)
        self.nickname_label.setEnabled(not microsoft)
        self.accounts.setEnabled(microsoft)
        self.login_button.setEnabled(microsoft)

    def add_microsoft_account(self):
        try:
            client_id, redirect_uri = self.read_microsoft_config()
            self.status.setText("Ожидаю вход в браузере Microsoft...")
            data = microsoft_login(client_id, redirect_uri)
            self.refresh_accounts()
            index = self.accounts.findData(data["id"])
            if index >= 0:
                self.accounts.setCurrentIndex(index)
            self.account_type.setCurrentIndex(1)
            self.status.setText(f'Аккаунт {data["name"]} добавлен.')
        except Exception as error:
            self.status.setText(f"Ошибка Microsoft-входа: {error}")

    def scan_mods(self):
        try:
            results = ExposedGuard(MOD_MANIFEST).scan_mods(GAME_DIR / "mods")
            approved = sum(state == "APPROVED" for _, state in results)
            blocked = sum(state == "BLOCKED" for _, state in results)
            unknown = sum(state == "UNREVIEWED" for _, state in results)
            if blocked or unknown:
                self.guard.setText("EXPOSED GUARD: ПРОВЕРКА НЕ ПРОЙДЕНА")
                self.status.setText(
                    f"Моды: {approved} разрешено, {blocked} запрещено, "
                    f"{unknown} не проверено."
                )
            else:
                self.guard.setText("EXPOSED GUARD: OK")
                self.status.setText(f"Проверено модов: {approved}.")
        except Exception as error:
            self.guard.setText("EXPOSED GUARD: ОШИБКА")
            self.status.setText(f"Ошибка проверки: {error}")

    def add_mod_to_policy(self, status):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите JAR-мод", str(GAME_DIR / "mods"), "Minecraft mods (*.jar)"
        )
        if not path:
            return
        try:
            guard = ExposedGuard(MOD_MANIFEST)
            digest = guard.add_mod(path, status)
            label = "разрешён" if status == "approved" else "запрещён"
            self.guard.setText(f"EXPOSED GUARD: мод {label}")
            self.status.setText(f"{Path(path).name}: SHA-256 {digest[:12]}…")
        except Exception as error:
            self.status.setText(f"Ошибка списка модов: {error}")

    def start_game(self):
        version = self.version.currentText().strip()
        if not version:
            self.status.setText("Выберите версию Minecraft.")
            return

        self.play.setEnabled(False)
        try:
            guard = ExposedGuard(MOD_MANIFEST)
            results = guard.scan_mods(GAME_DIR / "mods")
            rejected = [(path, state) for path, state in results if state != "APPROVED"]
            if rejected:
                path, state = rejected[0]
                self.guard.setText(f"EXPOSED GUARD: {state}")
                self.status.setText(
                    f"Запуск остановлен: {path.name} — добавьте его в разрешённые "
                    "или удалите из mods."
                )
                return

            self.guard.setText(f"EXPOSED GUARD: OK ({len(results)} модов)")
            launcher = MinecraftLauncher(GAME_DIR)
            installed_ids = {
                item["id"] for item in discover_installed_versions(GAME_DIR)
            }
            if version not in installed_ids:
                self.status.setText(f"Установка официальной версии {version}...")
                QApplication.processEvents()
                launcher.install(version)

            if self.account_type.currentText().startswith("Microsoft"):
                account_id = self.accounts.currentData()
                if not account_id:
                    raise ValueError("Добавьте и выберите Microsoft-аккаунт.")
                client_id, redirect_uri = self.read_microsoft_config()
                account_data = get_saved_account(account_id, client_id, redirect_uri)
                self.status.setText(f"Запуск {version} для {account_data['name']}...")
                launcher.launch_microsoft(version, account_data)
            else:
                nickname = launcher.validate_offline_username(self.nickname.text())
                self.status.setText(f"Запуск {version} для {nickname}...")
                launcher.launch_offline(version, nickname)

            self.status.setText(f"Minecraft {version} запускается!")
        except Exception as error:
            self.status.setText(f"Ошибка: {error}")
        finally:
            self.play.setEnabled(True)


def main():
    app = QApplication(sys.argv)
    window = ExposedLauncher()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
