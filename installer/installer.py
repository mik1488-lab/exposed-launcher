import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

REPOSITORY = "mik1488-lab/exposed-launcher"
ASSET_NAME = "MELIODAS-LAUNCHER-Windows.zip"
APP_NAME = "MELIODAS LAUNCHER"


class Installer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} — Установка")
        self.geometry("510x260")
        self.resizable(False, False)
        self.configure(bg="#171522")
        self.destination = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / "MELIODAS-LAUNCHER"
        self.path_var = tk.StringVar(value=str(self.destination))
        self.status = tk.StringVar(value="Установщик загрузит последнюю версию с GitHub.")
        tk.Label(self, text=APP_NAME, fg="#c8a7ff", bg="#171522",
                 font=("Segoe UI", 19, "bold")).pack(pady=(18, 4))
        tk.Label(self, text="Установка последней версии", fg="white", bg="#171522",
                 font=("Segoe UI", 10)).pack()
        row = tk.Frame(self, bg="#171522")
        row.pack(fill="x", padx=22, pady=(22, 8))
        tk.Entry(row, textvariable=self.path_var, width=48).pack(side="left", fill="x", expand=True)
        tk.Button(row, text="Обзор…", command=self.choose).pack(side="left", padx=(7, 0))
        self.progress = ttk.Progressbar(self, mode="indeterminate")
        self.progress.pack(fill="x", padx=22, pady=8)
        tk.Label(self, textvariable=self.status, fg="#d5d1e2", bg="#171522",
                 wraplength=460).pack(pady=4)
        self.install_button = tk.Button(self, text="УСТАНОВИТЬ", command=self.start_install,
                                        bg="#7950c7", fg="white", activebackground="#9068df",
                                        font=("Segoe UI", 10, "bold"), relief="flat", padx=24, pady=9)
        self.install_button.pack(pady=12)

    def choose(self):
        chosen = filedialog.askdirectory(initialdir=self.path_var.get(), title="Папка установки")
        if chosen:
            self.path_var.set(chosen)

    def start_install(self):
        target = Path(self.path_var.get()).expanduser()
        if not str(target).strip():
            messagebox.showerror(APP_NAME, "Укажите папку установки.")
            return
        self.install_button.config(state="disabled")
        self.progress.start(10)
        threading.Thread(target=self.install, args=(target,), daemon=True).start()

    def set_status(self, value):
        self.after(0, self.status.set, value)

    def install(self, target):
        try:
            self.set_status("Получаю информацию о последнем выпуске…")
            request = urllib.request.Request(
                f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
                headers={"User-Agent": "MeliodasLauncher-Setup", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                release = json.loads(response.read().decode("utf-8"))
            asset = next((item for item in release.get("assets", [])
                          if item.get("name") == ASSET_NAME), None)
            if not asset:
                raise RuntimeError("В последнем выпуске GitHub пока нет архива лаунчера. Попробуйте позже.")
            target.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="meliodas-setup-") as temp:
                archive = Path(temp) / ASSET_NAME
                self.set_status(f"Скачиваю MELIODAS LAUNCHER {release.get('tag_name', '')}…")
                download = urllib.request.Request(
                    asset["browser_download_url"], headers={"User-Agent": "MeliodasLauncher-Setup"}
                )
                with urllib.request.urlopen(download, timeout=60) as response, archive.open("wb") as output:
                    shutil.copyfileobj(response, output)
                self.set_status("Распаковываю файлы…")
                with zipfile.ZipFile(archive) as bundle:
                    root = target.resolve()
                    for item in bundle.infolist():
                        destination = (target / item.filename).resolve()
                        if destination != root and root not in destination.parents:
                            raise RuntimeError("Архив содержит недопустимый путь.")
                    bundle.extractall(target)
            exe = target / "MELIODAS-LAUNCHER.exe"
            if not exe.is_file():
                candidates = list(target.rglob("MELIODAS-LAUNCHER.exe"))
                if not candidates:
                    raise RuntimeError("В скачанном архиве не найден MELIODAS-LAUNCHER.exe.")
                exe = candidates[0]
            self.create_shortcut(exe)
            self.after(0, self.finish, exe)
        except Exception as error:
            self.after(0, self.fail, str(error))

    def create_shortcut(self, exe):
        desktop = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
        shortcut = desktop / "MELIODAS LAUNCHER.lnk"
        script = (
            '$s=(New-Object -COM WScript.Shell).CreateShortcut('
            + "'" + str(shortcut).replace("'", "''") + "'"
            + ');$s.TargetPath=' + "'" + str(exe).replace("'", "''") + "'"
            + ';$s.WorkingDirectory=' + "'" + str(exe.parent).replace("'", "''") + "'"
            + ';$s.Save()'
        )
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def finish(self, exe):
        self.progress.stop()
        self.status.set("Установка завершена. Ярлык создан на рабочем столе.")
        self.install_button.config(state="normal", text="ЗАПУСТИТЬ")
        self.install_button.config(command=lambda: os.startfile(exe))
        messagebox.showinfo(APP_NAME, "MELIODAS LAUNCHER установлен!")

    def fail(self, error):
        self.progress.stop()
        self.install_button.config(state="normal")
        self.status.set("Не удалось завершить установку.")
        messagebox.showerror(APP_NAME, error)


if __name__ == "__main__":
    Installer().mainloop()
