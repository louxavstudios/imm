# IMM

A modern Windows app by [Louxav Studio](https://louxav.com) for browsing and organizing Icarus mods. It works alongside [Jimk72's original Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software), using its existing mod library and catalog.

Built with [EDK by Ecxo Interactive](https://github.com/ecxogames/edk).

## Download

[Download the latest Windows installer](https://github.com/louxavstudios/imm/releases/latest)

1. Set up the original Icarus Mod Manager first.
2. Download and run the IMM setup file.
3. Open IMM. If your installation isn't detected, choose **Help → Locate IMM**.

Requires 64-bit Windows and Microsoft Edge WebView2 Runtime. No GitHub account, sign-in, or separate programming tools are necessary. The installer is unsigned, so Windows may display a security warning.

## Features

- Browse and search mods with thumbnails, descriptions and separate draggable readme windows.
- Sort and filter by author, version, compatibility and file format from the Browse Mods list header. The newest compatibility week is selected first.
- Install catalog PAKs directly, and remove installed game packages from the Library. Removed files are kept in a recovery folder.
- Download EXMOD, EXMODZ and ZIP files for importing into original IMM.
- Share mod lists with friends using a text file or the clipboard.
- Launch Icarus directly.
- Check for new IMM versions automatically.

To import EXMOD/EXMODZ, merge mods and refresh the original mod database, use **Help → Open original IMM**. Shared mod lists help you find missing mods and compare versions.

## Updates

IMM checks for updates on startup. When a new release is available, approve the download and installation. IMM verifies the installer against GitHub's published checksum, then reopens automatically after successful setup. You can also check manually from the Help menu.

## Source code

The source and release history are public so anyone can inspect them. Developers can find the build instructions and credits in [BUILDING.md](BUILDING.md).
