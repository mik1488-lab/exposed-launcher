# MELIODAS LAUNCHER

Windows Minecraft launcher built with Python, PySide6 and minecraft-launcher-lib.

## Features

- Meliodas Folder Lock: a launcher password gate before managing or launching installed versions.
- Official Minecraft release list loaded from Mojang's version manifest.
- Custom profiles and snapshots are not shown or launched by the version picker.
- Meliodas Shield: SHA-256 mod allowlist; unknown or blocked JARs stop launch.
- Microsoft account sign-in for accounts that own Minecraft.
- Offline nickname mode for local single-player use.
- Microsoft refresh tokens stored in the operating system credential store through `keyring`.

## Folder Lock

On first launch, create a password of at least 8 characters. The launcher stores a salted PBKDF2-HMAC-SHA256 verifier, not the plaintext password. You must unlock the versions area in the launcher before starting or installing a game version.

**Security limitation:** this is an application-level access gate, not filesystem encryption or a Windows folder password. Someone with direct access to the Windows account and game files can bypass the launcher UI. It does not make local files tamper-proof.

## Version policy

The version picker is populated only from Mojang's official release manifest. The launcher ignores custom profile folders and snapshots. Versions are installed through minecraft-launcher-lib. This first version does not provide mod-loader profiles such as Fabric or Forge.

## Mod verification

Place JAR mods in `game/mods`. Each file is checked by SHA-256 against `config/approved_mods.json`. Unknown files are rejected by default. Users cannot approve arbitrary mods from the UI; trusted hashes must be included in a developer-controlled catalog. The initial catalog is empty, so any mod JAR is rejected until a trusted catalog is shipped.

This is a local launcher check, not server-side anti-cheat. A user who controls their computer can modify the launcher or game files; a multiplayer server needs its own server-side anti-cheat and validation.

## Accounts

- Microsoft mode requires a valid Microsoft application registration and Minecraft ownership.
- Configure the Client ID in `config/microsoft.json` and use the registered redirect URI.
- Offline mode is intended for local single-player; it does not authenticate the user to online-mode servers.

## Development

```bash
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

Test in a Windows desktop session before distributing the executable.
