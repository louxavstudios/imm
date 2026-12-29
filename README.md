# IMM · Louxav Studio

An independent Windows front end for [Jimk72's Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software). This first build uses the original app's local data and a separate Louxav interface based on Oreo. No IMM binaries, skins, mod databases or personal settings are distributed.

## Run

1. Install Node.js 22 or newer and set up original IMM at least once.
2. Download and extract this repository into its own folder. Drag the folder containing IcarusModManager.exe onto **Start.cmd**. Double-click also detects common locations including OneDrive/Apps/Icarus Mod Manager.
3. Keep the console open while using the local browser interface. Press Ctrl+C in the console to stop it.

Alternatively run `node server.js "C:\Games\Icarus Mod Manager"`. Only select a trusted installation. No npm install needed. A random loopback port and per-session key restrict access. Keep the console URL private.

## What works

- Search extracted mods, descriptions and the cached catalog. Press / to search. The refresh icon rereads disk after IMM changes. Version differences are exact string comparisons by matching author and name, not upgrade recommendations.
- Open GitHub EXMODZ downloads and author notes from catalog records that expose supported links. Review third-party mods before importing them.
- Prepare an ordered merge checklist. Shared EXMOD file names show potential overlap, not confirmed conflicts. Copy the list before closing or reloading. The selection is not sent to IMM.
- Review the last recorded merge separately from the game's top-level mods folder.
- Enable or disable an individual PAK by changing its suffix between .pak and .pak.disabled. Close the game and IMM and back up mods first. This requires a writable filesystem supporting hard links. The operation refuses existing destinations. A merged PAK toggles as one unit. Rebuilding in IMM may recreate an enabled copy.
- Launch Icarus through Steam and compare the local executable version to the official BetaInfo.json feed on demand.

## Compatibility boundary

The reader targets the file layout observed in IMM 2.5.2. It reads ExtractedMods.json, Extracted_Mods, mods.json, LastMergedMods.txt and IcarusModManager.ini. Only the explicit package toggle changes a game file name. No background updates or automatic downloads run.

Use **Open original IMM** for importing, refreshing upstream databases, rebuilding game data, resolving conflicts, merging, installing, developer tools, settings and applying official patches. Return and refresh afterward. Future schema changes may require adapter updates. The mirror itself is updated separately through this repository.

## Testing

Run `node test.js` for parser fixtures and temporary package file tests. Run `node --check server.js` and `node --check app.js` for syntax. Before release, verify startup on Windows, compare all views against IMM, test a disposable PAK and check the live update feed. Do not commit installation data.
