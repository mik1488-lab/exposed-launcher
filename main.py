import json
import os
import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from launcher.accounts import get_saved_account, load_accounts, microsoft_login
from launcher.folder_lock import FolderLock
from launcher.integrity import MeliodasShield
from launcher.minecraft import MinecraftLauncher
from launcher.versions import discover_installed_versions, get_versions, verify_official_installation


BASE_DIR = Path(__file__).resolve().parent
GAME_DIR = BASE_DIR / "game"
CONFIG_DIR = BASE_DIR / "config"
MOD_MANIFEST = CONFIG_DIR / "approved_mods.json"
MICROSOFT_CONFIG = CONFIG_DIR / "microsoft.json"
FOLDER_LOCK_CONFIG = Path(os.environ.get("APPDATA", Path.home() / ".config")) / "MELIODAS-LAUNCHER" / "folder_lock.json"


class MeliodasLauncher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MELIODAS LAUNCHER")
        self.resize(1000, 720)
        self.setMinimumSize(820, 620)
        self.folder_lock = FolderLock(FOLDER_LOCK_CONFIG)
        self.versions_unlocked = False
        self.official_versions = []

        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #101018; color: white; font-family: Segoe UI; }
            QLabel#logo { color: #a855f7; font-size: 34px; font-weight: bold; }
            QLabel#subtitle { color: #9999aa; font-size: 13px; }
            QFrame#panel { background-color: #191925; border: 1px solid #343044; border-radius: 14px; }
            QComboBox, QLineEdit { background: #242435; border: 1px solid #51416c; border-radius: 8px; padding: 10px; color: white; min-height: 20px; }
            QPushButton { background: #7c3aed; border: none; border-radius: 9px; padding: 10px; color: white; font-size: 13px; font-weight: bold; }
            QPushButton:hover { background: #9333ea; }
            QPushButton:disabled { background: #444055; }
            QPushButton#play { font-size: 19px; padding: 16px; }
        """)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(13)

        logo = QLabel("MELIODAS")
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
        self.account_type.addItems(["Офлайн-аккаунт (одиночная игра)", "Microsoft (лицензия)"])
        self.account_type.currentTextChanged.connect(self.on_account_type_changed)
        form.addWidget(self.account_type)

        form.addWidget(QLabel("Ник игрока"))
        self.nickname = QLineEdit()
        self.nickname.setPlaceholderText("3–16 символов: латиница, цифры, _")
        form.addWidget(self.nickname)

        self.accounts = QComboBox()
        self.login_button = QPushButton("Добавить Microsoft")
        self.login_button.clicked.connect(self.add_microsoft_account)
        form.addWidget(self.accounts)
        form.addWidget(self.login_button)

        form.addWidget(QLabel("Официальная версия Minecraft"))
        self.version = QComboBox()
        self.version.setEditable(False)
        form.addWidget(self.version)

        self.refresh_versions_button = QPushButton("Обновить список официальных версий")
        self.refresh_versions_button.clicked.connect(self.refresh_versions)
        form.addWidget(self.refresh_versions_button)

        self.lock_status = QLabel("MELIODAS FOLDER LOCK: ЗАБЛОКИРОВАНО")
        self.lock_status.setStyleSheet("color: #fbbf24; font-weight: bold;")
        form.addWidget(self.lock_status)
        self.unlock_button = QPushButton("Разблокировать папку versions")
        self.unlock_button.clicked.connect(self.unlock_versions)
        form.addWidget(self.unlock_button)

        self.guard = QLabel("MELIODAS SHIELD: ОЖИДАЕТ ПРОВЕРКИ")
        self.guard.setStyleSheet("color: #fbbf24; font-weight: bold;")
        form.addWidget(self.guard)
        scan_button = QPushButton("Проверить моды")
        scan_button.clicked.connect(self.scan_mods)
        form.addWidget(scan_button)

        layout.addWidget(panel)
        self.status = QLabel("Добро пожаловать в Meliodas Launcher")
        self.status.setStyleSheet("color: #a78bfa;")
        layout.addWidget(self.status)

        self.play = QPushButton("ИГРАТЬ")
        self.play.setObjectName("play")
        self.play.clicked.connect(self.start_game)
        layout.addWidget(self.play)

        self.refresh_accounts()
        self.on_account_type_changed(self.account_type.currentText())
        self.refresh_versions()
        self.ensure_folder_password()

    def ensure_folder_password(self):
        if self.folder_lock.is_configured():
            self.status.setText("Папка versions защищена паролем. Разблокируйте её для запуска.")
            return
        password, ok = QInputDialog.getText(
            self, "Создать пароль Folder Lock",
            "Придумайте пароль для папки versions (минимум 8 символов):",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            self.status.setText("Folder Lock не настроен. Версии заблокированы.")
            return
        confirm, confirmed = QInputDialog.getText(
            self, "Подтвердите пароль", "Повторите пароль:",
            QLineEdit.EchoMode.Password,
        )
        if not confirmed or password != confirm:
            QMessageBox.warning(self, "Meliodas Folder Lock", "Пароли не совпали. Попробуйте разблокировать папку позже.")
            return
        try:
            self.folder_lock.set_password(password)
            self.versions_unlocked = True
            self.set_folder_lock_status(True)
        except Exception as error:
            QMessageBox.critical(self, "Ошибка Folder Lock", str(error))

    def set_folder_lock_status(self, unlocked):
        self.versions_unlocked = unlocked
        if unlocked:
            self.lock_status.setText("MELIODAS FOLDER LOCK: РАЗБЛОКИРОВАНО")
            self.lock_status.setStyleSheet("color: #4ade80; font-weight: bold;")
            self.unlock_button.setText("Заблокировать папку versions")
        else:
            self.lock_status.setText("MELIODAS FOLDER LOCK: ЗАБЛОКИРОВАНО")
            self.lock_status.setStyleSheet("color: #fbbf24; font-weight: bold;")
            self.unlock_button.setText("Разблокировать папку versions")

    def unlock_versions(self):
        if self.versions_unlocked:
            self.set_folder_lock_status(False)
            self.status.setText("Доступ к управлению версиями заблокирован в лаунчере.")
            return
        if not self.folder_lock.is_configured():
            self.ensure_folder_password()
            return
        password, ok = QInputDialog.getText(
            self, "Meliodas Folder Lock", "Введите пароль:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return
        if self.folder_lock.verify(password):
            self.set_folder_lock_status(True)
            self.status.setText("Папка versions разблокирована в лаунчере.")
        else:
            QMessageBox.warning(self, "Meliodas Folder Lock", "Неверный пароль.")

    def read_microsoft_config(self):
        if not MICROSOFT_CONFIG.exists():
            raise ValueError("Не найден config/microsoft.json.")
        data = json.loads(MICROSOFT_CONFIG.read_text(encoding="utf-8"))
        client_id = str(data.get("client_id", "")).strip()
        redirect_uri = str(data.get("redirect_uri", "http://localhost:8765/callback")).strip()
        if not client_id:
            raise ValueError("Для Microsoft-входа добавьте Client ID в config/microsoft.json.")
        return client_id, redirect_uri

    def refresh_accounts(self):
        self.accounts.clear()
        try:
            for account in load_accounts():
                self.accounts.addItem(
                    f'{account.get("name", "Microsoft")} (Microsoft)', account.get("id")
                )
        except Exception as error:
            self.status.setText(f"Ошибка списка аккаунтов: {error}")

    def refresh_versions(self):
        self.version.clear()
        self.version.addItem("Загрузка официальных версий...")
        self.version.setEnabled(False)
        QApplication.processEvents()
        try:
            self.official_versions = get_versions()
            self.version.clear()
            for version_id in self.official_versions:
                self.version.addItem(version_id)
            if not self.official_versions:
                raise ValueError("Mojang не вернул список релизов.")
            preferred = self.version.findText("1.21.11")
            if preferred >= 0:
                self.version.setCurrentIndex(preferred)
            self.version.setEnabled(True)
            installed = discover_installed_versions(GAME_DIR, self.official_versions)
            self.status.setText(
                f"Официальных релизов: {len(self.official_versions)} · Установлено: {len(installed)}"
            )
        except Exception as error:
            self.version.clear()
            self.version.setEnabled(False)
            self.status.setText(f"Не удалось получить официальный список Mojang: {error}")

    def on_account_type_changed(self, account_type):
        microsoft = account_type.startswith("Microsoft")
        self.nickname.setEnabled(not microsoft)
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
            results = MeliodasShield(MOD_MANIFEST).scan_mods(GAME_DIR / "mods")
            approved = sum(state == "APPROVED" for _, state in results)
            rejected = [(path, state) for path, state in results if state != "APPROVED"]
            if rejected:
                self.guard.setText("MELIODAS SHIELD: ПРОВЕРКА НЕ ПРОЙДЕНА")
                self.status.setText(
                    f"Моды: {approved} из {len(results)} доверены; "
                    f"{len(rejected)} не разрешены или запрещены."
                )
            else:
                self.guard.setText("MELIODAS SHIELD: OK")
                self.status.setText(f"Проверено модов: {approved}.")
        except Exception as error:
            self.guard.setText("MELIODAS SHIELD: ОШИБКА")
            self.status.setText(f"Ошибка проверки: {error}")

    def start_game(self):
        if not self.versions_unlocked:
            QMessageBox.information(
                self, "Meliodas Folder Lock",
                "Сначала разблокируйте папку versions паролем.",
            )
            return
        version = self.version.currentText().strip()
        if not version or version not in self.official_versions:
            self.status.setText("Можно запускать только версии из официального списка Mojang.")
            return

        self.play.setEnabled(False)
        try:
            results = MeliodasShield(MOD_MANIFEST).scan_mods(GAME_DIR / "mods")
            rejected = [(path, state) for path, state in results if state != "APPROVED"]
            if rejected:
                path, state = rejected[0]
                self.guard.setText(f"MELIODAS SHIELD: {state}")
                self.status.setText(
                    f"Запуск остановлен: {path.name} — мод не входит в доверенный каталог."
                )
                return

            self.guard.setText(f"MELIODAS SHIELD: OK ({len(results)} модов)")
            launcher = MinecraftLauncher(GAME_DIR)
            installed_ids = {
                item["id"] for item in discover_installed_versions(GAME_DIR, self.official_versions)
            }
            if version not in installed_ids:
                self.status.setText(f"Установка официальной версии {version}...")
                QApplication.processEvents()
                launcher.install(version)

            verify_official_installation(GAME_DIR, version)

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
    window = MeliodasLauncher()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
