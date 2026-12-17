# EXPOSED LAUNCHER

Windows Minecraft launcher built with Python, PySide6 and minecraft-launcher-lib.

## Features

- Offline profile launch using a nickname.
- Microsoft account sign-in for accounts that own Minecraft.
- Refresh tokens stored in the operating system credential store through `keyring`.
- Installed Minecraft profiles discovered from `game/versions/<profile>/<profile>.json`.
- SHA-256 mod policy: approved, blocked, or unreviewed JAR files.

## Mod verification

Put mods in `game/mods`. Before launching, each JAR is checked against `config/approved_mods.json`.
Use the launcher buttons to add a JAR to the approved or blocked list. The policy follows the file's SHA-256 hash, so replacing or modifying a JAR makes it unreviewed again. Unreviewed and blocked files stop launch.

This is a local integrity allow/deny list, not an antivirus or a guarantee that an approved mod is safe.

## Custom versions

Copy a complete Minecraft profile into `game/versions` with this structure:

```text
game/
  versions/
    my-profile/
      my-profile.json
      my-profile.jar
```

The profile JSON must have an `id` equal to the folder name and valid Minecraft version metadata. Compatible mod-loader profiles may also be discovered.

## Microsoft account setup

1. Register a desktop application in Microsoft Entra/Azure and configure the public-client / desktop redirect URI `http://localhost:8765/callback`.
2. Copy the application's Client ID.
3. Paste it into `client_id` in `config/microsoft.json`. Keep the redirect URI identical to the one registered in the application.
4. Choose Microsoft account in the launcher, click Add Microsoft, sign in in the browser, then paste the final redirected URL into the dialog.

Microsoft sign-in requires a valid application registration and Microsoft's Minecraft API permission. Accounts without Minecraft ownership cannot launch Java Edition.

## Development

```bash
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

The launcher still needs testing in a real Windows desktop session before distribution.
