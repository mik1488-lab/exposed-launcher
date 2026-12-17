import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from launcher.integrity import ExposedGuard
from launcher.minecraft import MinecraftLauncher


class ExposedLauncher(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("EXPOSED LAUNCHER")
        self.resize(1050, 680)
        self.setMinimumSize(850, 580)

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

            QLabel#subtitle {
                color: #9999aa;
                font-size: 13px;
            }

            QFrame#panel {
                background-color: #191925;
                border: 1px solid #343044;
                border-radius: 14px;
            }

            QComboBox, QLineEdit {
                background: #242435;
                border: 1px solid #51416c;
                border-radius: 8px;
                padding: 12px;
                color: white;
                min-height: 22px;
            }

            QPushButton {
                background: #7c3aed;
                border: none;
                border-radius: 10px;
                padding: 14px;
                color: white;
                font-size: 15px;
                font-weight: bold;
            }

            QPushButton:hover {
                background: #9333ea;
            }

            QPushButton:disabled {
                background: #444055;
            }

            QPushButton#play {
                font-size: 19px;
                padding: 18px;
            }
        """)

        root = QWidget()
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        logo = QLabel("EXPOSED")
        logo.setObjectName("logo")

        subtitle = QLabel("MINECRAFT LAUNCHER")
        subtitle.setObjectName("subtitle")

        layout.addWidget(logo)
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")

        form = QVBoxLayout(panel)
        form.setContentsMargins(25, 25, 25, 25)
        form.setSpacing(15)

        title = QLabel("Настройки игры")
        title.setFont(QFont("Segoe UI", 17, QFont.Weight.Bold))
        form.addWidget(title)

        form.addWidget(QLabel("Тип аккаунта"))

        self.account_type = QComboBox()
        self.account_type.addItems([
            "Офлайн-аккаунт",
            "Лицензионный аккаунт Microsoft",
        ])
        form.addWidget(self.account_type)

        form.addWidget(QLabel("Ник игрока"))

        self.nickname = QLineEdit()
        self.nickname.setPlaceholderText("Введите свой ник")
        form.addWidget(self.nickname)

        form.addWidget(QLabel("Версия Minecraft"))

        self.version = QComboBox()
        self.version.addItems([
            "1.8.9",
            "1.12.2",
            "1.16.5",
            "1.17.1",
            "1.18.2",
            "1.19.2",
            "1.20.1",
            "1.20.4",
            "1.21.1",
            "1.21.4",
            "1.21.11",
        ])
        form.addWidget(self.version)

        form.addWidget(QLabel("Загрузчик"))

        self.loader = QComboBox()
        self.loader.addItems([
            "Vanilla",
            "Fabric",
            "Forge",
            "NeoForge",
        ])
        form.addWidget(self.loader)

        self.guard = QLabel("EXPOSED GUARD: ОЖИДАЕТ ПРОВЕРКИ")
        self.guard.setStyleSheet("color: #fbbf24; font-weight: bold;")
        form.addWidget(self.guard)

        layout.addWidget(panel)

        footer = QHBoxLayout()

        self.status = QLabel("Готов к запуску")
        self.status.setStyleSheet("color: #a78bfa;")

        footer.addWidget(self.status)
        footer.addStretch()
        layout.addLayout(footer)

        self.play = QPushButton("ИГРАТЬ")
        self.play.setObjectName("play")
        self.play.clicked.connect(self.start_game)
        layout.addWidget(self.play)

    def start_game(self):
        nickname = self.nickname.text().strip()

        if not nickname:
            self.status.setText("Введите ник игрока!")
            return

        account = self.account_type.currentText()
        if account == "Лицензионный аккаунт Microsoft":
            self.status.setText(
                "Microsoft-авторизация пока не подключена."
            )
            return

        if self.loader.currentText() != "Vanilla":
            self.status.setText(
                "Этот загрузчик пока не подключён."
            )
            return

        base_dir = Path(__file__).resolve().parent
        game_dir = base_dir / "game"
        mods_dir = game_dir / "mods"
        manifest = base_dir / "config" / "approved_mods.json"

        self.play.setEnabled(False)

        try:
            guard = ExposedGuard(manifest)

            if mods_dir.exists():
                for mod in sorted(mods_dir.iterdir()):
                    if mod.is_dir():
                        continue

                    result = guard.check_mod(mod)
                    if result != "APPROVED":
                        self.guard.setText(f"EXPOSED GUARD: {result}")
                        self.status.setText(
                            f"Заблокирован файл: {mod.name}"
                        )
                        return

            self.guard.setText("EXPOSED GUARD: OK")

            version = self.version.currentText()
            self.status.setText(f"Установка Minecraft {version}...")
            QApplication.processEvents()

            launcher = MinecraftLauncher(game_dir)
            launcher.install(version)

            self.status.setText(f"Запуск Minecraft {version}...")
            QApplication.processEvents()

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
