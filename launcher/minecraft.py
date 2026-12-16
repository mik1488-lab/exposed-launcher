
import subprocess
from pathlib import Path
import minecraft_launcher_lib


class MinecraftLauncher:

    def __init__(self, game_dir):
        self.game_dir = Path(game_dir).resolve()
        self.game_dir.mkdir(parents=True, exist_ok=True)

    def install(self, version, callback=None):
        minecraft_launcher_lib.install.install_minecraft_version(
            version,
            str(self.game_dir),
            callback=callback
        )

    def launch_offline(self, version, nickname):
        if not nickname or not nickname.strip():
            raise ValueError("Введите ник!")

        options = minecraft_launcher_lib.utils.generate_test_options()
        options["username"] = nickname.strip()

        command = minecraft_launcher_lib.command.get_minecraft_command(
            version,
            str(self.game_dir),
            options
        )

        return subprocess.Popen(
            command,
            cwd=str(self.game_dir)
        )
