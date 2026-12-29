# IMM 0.0.6 · Louxav Studio

A Windows desktop front end for [Jimk72’s Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software), built with [Ecxo Interactive EDK](https://github.com/ecxogames/edk). The EDK C++ window hosts the Louxav UI in WebView2 and calls embedded Python through invokeBridge. No Node server, browser tab or separate Python installation is required at runtime.

## Install

Download **IMM-Setup-0.0.6.exe** from [Releases](https://github.com/louxavstudios/imm/releases). Requires 64-bit Windows, Microsoft Edge WebView2 Runtime and a trusted original IMM installation. Launch IMM from Start. Use **Locate IMM** if your installation is not detected. Your folder selection is saved under %LOCALAPPDATA%\Louxav\IMM.


## Desktop controls and updates

The custom EDK titlebar holds the tabs, search, refresh and window controls. Drag the open space between the tabs and search. Press / to search. File selection and package confirmation use Windows dialogs.

Louxav IMM checks the latest stable release in this private repository on startup. Install GitHub CLI and sign in with `gh auth login` using an account with repository access. Choose **Help → Check for app updates** to check again. After approval the app downloads the matching installer, verifies its SHA-256 against GitHub release metadata and requests Windows elevation. The installer is unsigned. Declining keeps the current version. The original manager has its own separate update check.

Manual version and update checks show results in Windows dialogs. Automatic checks stay quiet unless a release is available. Icons use [Material Symbols Rounded](https://github.com/google/material-design-icons) by Google, bundled under the [Apache 2.0 license](ui/pages/material-license.txt).

## Browse Mods and Library

Search switches to Browse Mods immediately. Each list has a details panel with artwork, available formats, description, versions, compatibility, dates and file information where supplied. Local images and GitHub-hosted mod artwork take precedence over the bundled [placeholder](https://static.vecteezy.com/system/resources/thumbnails/004/141/669/small/no-photo-or-blank-image-icon-loading-images-or-missing-image-mark-image-not-available-or-image-coming-soon-sign-simple-nature-silhouette-in-frame-isolated-illustration-vector.jpg). Use the question mark beside Launch Icarus for update checks, installation location, original IMM and game file controls.

Browse Mods has a titlebar filter menu with collapsible author, version, compatibility and format sections. Select multiple values in a section (any selected value matches), and combine sections (all selected sections must match). Enable sorting in multiple sections to sort by priority in the order chosen. Make primary sort moves a section to the top priority. Reset all clears filters and sorting. Version and week ordering use numeric-aware comparison. Week labels with and without a W prefix are grouped. Readme opens a scrollable in-app viewer for extracted local readmes or raw GitHub documents. The viewer displays text and common Markdown formatting, with embedded HTML rendered as text. Links can still open their destination externally. Status messages and errors use Windows dialogs.

### Share a configuration

1. Open Library and select Import / Export. Start with all extracted mods, your previously saved selection or the last recorded merge. Remove, add and order entries as needed.
2. Copy to clipboard or export a UTF-8 .txt file. The list contains names, authors, versions and merge options. It excludes paths and mod binaries.
3. Your friend can paste the configuration or import the text file, check missing mods and version differences and apply the selection. Louxav saves it under %LOCALAPPDATA% per IMM installation. Changes to a preview are discarded when leaving it unless applied.
4. Download missing mods from the catalog, then import, merge and install in original IMM. A saved list does not alter your game files.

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

The app and installer icon use the [Icarus emblem](https://icarus.wiki.gg/images/Icarus_Emblem.png?3e0996). For an offline copy, place the source PNG at emblem.png before building. The build downloads the pinned EDK commit, SDK headers and runtime dependencies, then runs the EDK installer builder. Reserve sdk/ for the generated checkout. The installer is written to sdk/dist/IMM-Setup-0.0.6.exe.
