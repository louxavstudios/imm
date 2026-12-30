# IMM

A modern Windows app by [Louxav Studio](https://louxav.com) for browsing and organizing Icarus mods. It works alongside [Jimk72's original Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software), using its existing mod library and catalog.

Built with [EDK by Ecxo Interactive](https://github.com/ecxogames/edk).

## Download

[Download the latest Windows installer](https://github.com/louxavstudios/imm/releases/latest)

1. Set up the original Icarus Mod Manager first.
2. Download and run the IMM setup file.
3. Open IMM. If your installation isn't detected, choose **Help → Locate IMM**.

Requires 64-bit Windows and Microsoft Edge WebView2 Runtime. No GitHub account, sign-in, or separate programming tools are necessary. The installer is unsigned, so Windows may display a security warning.

## Managing mods

- **Browse Mods** lets you add a mod to your library or install it straight into Icarus.
- **Installed Mods** lists the game’s PAK files. You can disable, enable or remove a package without losing the saved mod.
- **Library** holds your extracted mods. Install one later or remove it from the library without changing the game.
- **Import / Export** in Library shares the saved mods as a ZIP. Imports keep existing entries with the same folder name.

Close Icarus before installing. Mods that change the same game tables may conflict. A merged PAK is managed as one package.

You can install supported mods without opening original IMM. Keep its folder for the catalog, settings, UnrealPak and extracted game data. Use the original tools to refresh those files after game updates.

## Updates

IMM checks for updates on startup. When a new release is available, approve the download and installation. IMM verifies the installer against GitHub's published checksum, then reopens automatically after successful setup. You can also check manually from the Help menu.

## Source code

The source and release history are public so anyone can inspect them. Developers can find the build instructions and credits in [BUILDING.md](BUILDING.md).
