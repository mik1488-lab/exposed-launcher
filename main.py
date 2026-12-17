import json
import os
import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QWidget,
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
        shell = QHBoxLayout(root)
        shell.setContentsMargins(18, 18, 18, 18)
        shell.setSpacing(16)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(205)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 16, 18)
        side.setSpacing(10)
        logo = QLabel("MELIODAS")
        logo.setObjectName("logo")
        subtitle = QLabel("MINECRAFT LAUNCHER")
        subtitle.setObjectName("subtitle")
        side.addWidget(logo)
        side.addWidget(subtitle)
        side.addSpacing(24)

        self.pages = QStackedWidget()
        self.page_buttons = []
        for label, index in [("Главная", 0), ("Версии", 1), ("Аккаунты", 2), ("Настройки", 3)]:
            button = QPushButton(label)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            side.addWidget(button)
            self.page_buttons.append(button)
        side.addStretch(1)
        side_note = QLabel("MELIODAS SHIELD\nЗащита и проверка файлов")
        side_note.setObjectName("sideNote")
        side.addWidget(side_note)
        shell.addWidget(sidebar)
        shell.addWidget(self.pages, 1)

        home = QWidget()
        home_layout = QVBoxLayout(home)
        home_layout.setContentsMargins(18, 12, 18, 12)
        home_layout.setSpacing(16)
        welcome = QLabel("Добро пожаловать")
        welcome.setObjectName("pageTitle")
        home_layout.addWidget(welcome)
        intro = QLabel("Выбери официальную версию Minecraft и нажми «Играть».")
        intro.setObjectName("subtitle")
        home_layout.addWidget(intro)

        play_panel = QFrame()
        play_panel.setObjectName("panel")
        play_layout = QVBoxLayout(play_panel)
        play_layout.setContentsMargins(24, 24, 24, 24)
        play_layout.setSpacing(13)
        play_layout.addWidget(QLabel("ВЫБОР ВЕРСИИ"))
        self.version = QComboBox()
        self.version.setEditable(False)
        play_layout.addWidget(self.version)
        self.play = QPushButton("ИГРАТЬ")
        self.play.setObjectName("play")
        self.play.clicked.connect(self.start_game)
        play_layout.addWidget(self.play)
        home_layout.addWidget(play_panel)
        home_layout.addStretch(1)
        self.status = QLabel("Добро пожаловать в Meliodas Launcher")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        home_layout.addWidget(self.status)
        self.pages.addWidget(home)

        versions_page = QWidget()
        versions_layout = QVBoxLayout(versions_page)
        versions_layout.setContentsMargins(18, 12, 18, 12)
        versions_layout.setSpacing(14)
        versions_title = QLabel("Версии Minecraft")
        versions_title.setObjectName("pageTitle")
        versions_layout.addWidget(versions_title)
        versions_info = QLabel("Список загружается из официального манифеста Mojang.\nПользовательские профили и неподтверждённые версии не добавляются.")
        versions_info.setObjectName("subtitle")
        versions_info.setWordWrap(True)
        versions_layout.addWidget(versions_info)
        self.refresh_versions_button = QPushButton("Обновить список официальных версий")
        self.refresh_versions_button.clicked.connect(self.refresh_versions)
        versions_layout.addWidget(self.refresh_versions_button)
        versions_layout.addStretch(1)
        self.pages.addWidget(versions_page)

        accounts_page = QWidget()
        accounts_layout = QVBoxLayout(accounts_page)
        accounts_layout.setContentsMargins(18, 12, 18, 12)
        accounts_layout.setSpacing(12)
        accounts_title = QLabel("Аккаунты")
        accounts_title.setObjectName("pageTitle")
        accounts_layout.addWidget(accounts_title)
        account_panel = QFrame()
        account_panel.setObjectName("panel")
        form = QVBoxLayout(account_panel)
        form.setContentsMargins(22, 20, 22, 20)
        form.setSpacing(10)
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
        form.addWidget(self.accounts)
        self.login_button = QPushButton("Добавить Microsoft")
        self.login_button.clicked.connect(self.add_microsoft_account)
        form.addWidget(self.login_button)
        accounts_layout.addWidget(account_panel)
        accounts_layout.addStretch(1)
        self.pages.addWidget(accounts_page)

        settings_page = QWidget()
        settings_layout = QVBoxLayout(settings_page)
        settings_layout.setContentsMargins(18, 12, 18, 12)
        settings_layout.setSpacing(12)
        settings_title = QLabel("Настройки и защита")
        settings_title.setObjectName("pageTitle")
        settings_layout.addWidget(settings_title)
        security_panel = QFrame()
        security_panel.setObjectName("panel")
        security_layout = QVBoxLayout(security_panel)
        security_layout.setContentsMargins(22, 20, 22, 20)
        security_layout.setSpacing(12)
        self.lock_status = QLabel("FOLDER LOCK: пароль не настроен")
        self.lock_status.setObjectName("status")
        security_layout.addWidget(self.lock_status)
        self.unlock_button = QPushButton("Настроить / разблокировать Folder Lock")
        self.unlock_button.clicked.connect(self.unlock_versions)
        security_layout.addWidget(self.unlock_button)
        self.guard = QLabel("MELIODAS SHIELD: ОЖИДАЕТ ПРОВЕРКИ")
        self.guard.setObjectName("status")
        security_layout.addWidget(self.guard)
        scan_button = QPushButton("Проверить моды")
        scan_button.clicked.connect(self.scan_mods)
        security_layout.addWidget(scan_button)
        settings_layout.addWidget(security_panel)
        settings_layout.addStretch(1)
        self.pages.addWidget(settings_page)

        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #0d0d15; color: #f4f0ff; font-family: Segoe UI; font-size: 13px; }
            QFrame#sidebar { background: #151420; border: 1px solid #29243a; border-radius: 16px; }
            QLabel#logo { color: #b77aff; font-size: 29px; font-weight: 900; letter-spacing: 1px; }
            QLabel#subtitle { color: #9892a8; font-size: 12px; }
            QLabel#pageTitle { color: #ffffff; font-size: 25px; font-weight: 700; }
            QLabel#sideNote { color: #777187; font-size: 11px; }
            QLabel#status { color: #bda2ff; font-weight: 600; }
            QFrame#panel { background-color: #171622; border: 1px solid #302a43; border-radius: 15px; }
            QComboBox, QLineEdit { background: #222031; border: 1px solid #48405e; border-radius: 9px; padding: 11px; color: white; min-height: 22px; }
            QPushButton { background: #7138c8; border: 1px solid #8650df; border-radius: 9px; padding: 11px; color: white; font-size: 13px; font-weight: 650; }
            QPushButton:hover { background: #8548df; }
            QPushButton:disabled { background: #393443; color: #999; }
            QPushButton#nav { background: transparent; border: 1px solid transparent; text-align: left; padding: 12px; color: #c5bfd3; }
            QPushButton#nav:hover { background: #211c30; border-color: #3c3155; }
            QPushButton#nav:checked { background: #302044; border-color: #7547ad; color: #ffffff; }
            QPushButton#play { font-size: 20px; padding: 17px; background: #8b45e8; border: 1px solid #a86aff; }
            QPushButton#play:hover { background: #9b5af2; }
        """)
        self.navigate(0)

        self.refresh_accounts()
        self.on_account_type_changed(self.account_type.currentText())
        self.refresh_versions()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, button in enumerate(self.page_buttons):
            button.setChecked(i == index)

    def ensure_folder_password(self):
        if self.folder_lock.is_configured():
            self.status.setText("Folder Lock настроен. Он не мешает запуску Minecraft.")
            return
        password, ok = QInputDialog.getText(
            self, "Создать пароль Folder Lock",
            "Придумайте пароль для папки versions (минимум 8 символов):",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            self.status.setText("Folder Lock не настроен. Minecraft можно запускать без пароля.")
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
            self.status.setText("Folder Lock закрыт. Запуск Minecraft остаётся доступен.")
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
            self.status.setText("Folder Lock разблокирован.")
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
