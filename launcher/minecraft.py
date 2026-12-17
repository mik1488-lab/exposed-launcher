import re
import subprocess
from pathlib import Path

import minecraft_launcher_lib


USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,16}$")


class MinecraftLauncher:
    def __init__(self, game_dir):
        self.game_dir = Path(game_dir).resolve()
        self.game_dir.mkdir(parents=True, exist_ok=True)

    def install(self, version, callback=None):
        minecraft_launcher_lib.install.install_minecraft_version(
            version,
            str(self.game_dir),
            callback=callback,
        )

    @staticmethod
    def validate_offline_username(nickname):
        nickname = nickname.strip()
        if not USERNAME_PATTERN.fullmatch(nickname):
            raise ValueError("Ник должен содержать 3–16 символов: латинские буквы, цифры или _.")
        return nickname

    def _launch(self, version, options):
        command = minecraft_launcher_lib.command.get_minecraft_command(
            version, str(self.game_dir), options
        )
        return subprocess.Popen(command, cwd=str(self.game_dir))

    def launch_offline(self, version, nickname):
        nickname = self.validate_offline_username(nickname)
        options = minecraft_launcher_lib.utils.generate_test_options()
        options["username"] = nickname
        options["disableMultiplayer"] = True
        return self._launch(version, options)

    def launch_microsoft(self, version, account_data):
        options = {
            "username": account_data["name"],
            "uuid": account_data["id"],
            "token": account_data["access_token"],
        }
        return self._launch(version, options)
