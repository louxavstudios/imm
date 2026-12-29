# IMM 0.0.2 · Louxav Studio

A Windows desktop front end for [Jimk72’s Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software), built with [Ecxo Interactive EDK](https://github.com/ecxogames/edk). The EDK C++ window hosts the Louxav UI in WebView2 and calls embedded Python through invokeBridge. No Node server, browser tab or separate Python installation is required at runtime.

## Install

Download **IMM-Setup-0.0.2.exe** from [Releases](https://github.com/louxavstudios/imm/releases). Requires 64-bit Windows, Microsoft Edge WebView2 Runtime and a trusted original IMM installation. Launch IMM from Start. Use **Locate IMM** if your installation is not detected. Your folder selection is saved under %LOCALAPPDATA%\Louxav\IMM.


## Desktop controls and updates

The custom EDK titlebar holds the tabs, search, refresh and window controls. Drag the open space between the tabs and search. Press / to search. File selection and package confirmation use Windows dialogs.

Louxav IMM checks the latest stable release in this private repository on startup. Install GitHub CLI and sign in with `gh auth login` using an account with repository access. Click **Louxav IMM 0.0.2** to check again. After approval the app downloads the matching installer, verifies its SHA-256 against GitHub release metadata and requests Windows elevation. The installer is unsigned. Declining keeps the current version. The original manager has its own separate update check.

## What works

- Search extracted mods, descriptions and the cached catalog. Press / to search. The refresh icon rereads disk after IMM changes. Version differences are exact string comparisons by matching author and name, not upgrade recommendations.
- Open GitHub EXMODZ downloads and author notes from catalog records that expose supported links. Review third-party mods before importing them.
- Prepare an ordered merge checklist. Shared EXMOD file names show potential overlap, not confirmed conflicts. Copy the list before closing or reloading. The selection is not sent to IMM.
- Review the last recorded merge separately from the game's top-level mods folder.
- Enable or disable an individual PAK by changing its suffix between .pak and .pak.disabled. Close the game and IMM and back up mods first. This requires a writable game folder. The operation refuses existing destinations. A merged PAK toggles as one unit. Rebuilding in IMM may recreate an enabled copy.
- Launch Icarus through Steam and compare the local executable version to the official BetaInfo.json feed on demand.

## Compatibility boundary

The reader targets the file layout observed in IMM 2.5.2. It reads ExtractedMods.json, Extracted_Mods, mods.json, LastMergedMods.txt and IcarusModManager.ini. Only the explicit package toggle changes a game file name. The original manager is never patched by this app.

Use **Open original IMM** for importing, refreshing upstream databases, rebuilding game data, resolving conflicts, merging, installing, developer tools, settings and applying official patches. Return and refresh afterward. Future schema changes may require adapter updates. The mirror itself is updated separately through this repository.


## Build on Windows x64

Install PowerShell 7, Python 3.11.9, Git, CMake, Visual Studio 2022 with desktop C++, Node for tests, and Inno Setup 6. Run these from the repository root.

```powershell
python -m unittest discover -s tests
node tests/ui.js
python build.py
```

The app and installer icon use the [Icarus emblem](https://icarus.wiki.gg/images/Icarus_Emblem.png?3e0996). For an offline copy, place the source PNG at emblem.png before building. The build downloads the pinned EDK commit, SDK headers and runtime dependencies, then runs the EDK installer builder. Reserve sdk/ for the generated checkout. The installer is written to sdk/dist/IMM-Setup-0.0.2.exe.
