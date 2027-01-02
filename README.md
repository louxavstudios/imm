# Icarus Launcher

A modern Windows app by [Louxav Studio](https://louxav.com) for browsing and organizing Icarus mods. It works alongside [Jimk72's original Icarus Mod Manager](https://github.com/Jimk72/Icarus_Software), using its existing mod library and catalog.

Built with [EDK by Ecxo Interactive](https://github.com/ecxogames/edk).

## Download

[Download the latest Windows installer](https://github.com/louxavstudios/imm/releases/latest)

1. Install Icarus and run the Louxav IMM installer.
2. Open Icarus Launcher. It looks for an existing copy of Jimk72's manager. If needed, approve the automatic download or choose an existing folder.
3. IMM looks for Icarus in Steam libraries and asks for the game folder if necessary.

Requires 64-bit Windows and Microsoft Edge WebView2 Runtime. No GitHub account, sign-in, or separate programming tools are necessary. The installer is unsigned, so Windows may display a security warning.

## Managing mods

The launcher opens the cached list and refreshes the online catalog on startup. Select **Update** in Browse Mods, Library or Installed Mods to replace outdated copies. Review the filenames before confirming. A backup is kept under %LOCALAPPDATA%/Louxav/IMM/Mod Backups. **Readme** opens in the details panel. The executable and shortcuts use Icarus Launcher while the installation folder remains IMM.

- **Browse Mods** lets you add a mod to your library or install it straight into Icarus. Star mods for later and use the star above the list to see your favourites across all weeks.
- **Installed Mods** lists the game’s PAK files. You can disable, enable or remove a package without losing the saved mod.
- **Library** holds your extracted mods. Install one later or remove it from the library without changing the game.
- **Import / Export** in Library shares the saved mods as a ZIP. Imports keep existing entries with the same folder name.

**Install all** adds missing library mods. **Uninstall all** moves all installed and disabled PAKs to recovery, including merged packages. Your saved library stays intact.

Close Icarus before installing. Mods that change the same game tables may conflict. A merged PAK is managed as one package.

You can install supported mods without opening original IMM. Keep its folder for the catalog, settings, UnrealPak and extracted game data. Use the original tools to refresh those files after game updates.

## Updates

IMM checks for updates on startup. When a new release is available, approve the download and installation. IMM verifies the installer against GitHub's published checksum, then reopens automatically after successful setup. You can also check manually from the Help menu.

## Source code

The source and release history are public so anyone can inspect them. Developers can find the build instructions and credits in [BUILDING.md](BUILDING.md).

## Map

Open **Map** and choose Olympus, Styx, Prometheus, Elysium or one of nine outposts from the dropdown. IMM reads the terrain tiles and markers from your installed game. The first load can take a moment and needs temporary disk space. Scroll to zoom, drag to pan, and click a marker for its grid cell. Filters control which locations appear. Some mission and procedural locations may be absent. **Open PinDrop** opens the community map in your browser. Field notes draw on RocketWerkz’s [Dangerous Horizons](https://store.steampowered.com/app/1648533/), [Great Hunts](https://store.steampowered.com/app/3315290/) and [Week 165 notes](https://store.steampowered.com/news/app/1149460/view/497186173135880617).

## Cheats (experimental)

Use only in trusted private games. Cheating may lead to bans where prohibited. Back up your saves. Choose **Cheats → Setup** even with Icarus closed. IMM downloads and verifies [UE4SS 4.0.0](https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0) if needed and installs the companion. Launch or restart Icarus after setup. To uninstall, close the game and remove only the `Icarus/Binaries/Win64/ue4ss/Mods/LouxavIMM` folder.

Switches reset on game restart. Reopen the crafting, Workshop or Biolab screen after changing costs. Requirements such as research prerequisites, missions and DLC still apply. Godmode tries to refill health, stamina, food, water and oxygen every 100 ms. **Partial** means a refill could not be verified.

For co-op, both players should update the companion and restart Icarus. Once in a prospect, the local host can turn on **Allow cheats for server clients** in Cheat settings. This allows every guest to request Godmode, Unlimited Carry and items for their own character through visible game chat. Guests use the usual controls, which send commands such as `!imm god on`, `!imm god off` `!imm carry on`, `!imm carry off` and `!imm give Uranium_Rod 1`. **Requested** means the command was sent. Check your stats before relying on it. Turning off guest access stops guest Godmode and Unlimited Carry and leaves delivered items in place. Dedicated servers are unsupported.

 These controls are unverified in live gameplay. An **On** status confirms a data edit, not a guarantee against death, resource loss or item wear. Restart the game if a change fails.

Click Update in Cheats if shown and restart Icarus. In a solo or host-approved prospect, use Give Item → Search Item, select a template and enter 1–999 in the row. Press Enter or click Give to confirm. Escape cancels. Check your inventory before retrying. Server rules and inventory space may limit delivery.

**Free Upgrades** temporarily adds 5,000 points to the Tech Tree, Talents, Solo, mount, pet and settlement point curves in solo or hosted prospects. Reopen the tree after toggling. Level, mission and prerequisite gates still apply. Switching off restores normal budgets. Purchased ranks can persist and leave a deficit. Back up your save first.

**Disable Storms** automatically clears active weather across the prospect for solo players and hosts. Other weather events can also end. The clock stays unchanged. Turn it off to allow future weather.

Godmode zeroes stamina action costs while enabled and restores the original costs when disabled. Unlimited Carry overrides the selected player’s reported inventory weight without changing item counts or capacity; inventory slots still apply.

### Edit local balances

In Cheats, select your Steam profile beside UE4SS. Open Cheat Workshop Currency or Cheat Legendary License and click a balance to edit it. Enter saves a pending amount and Escape cancels the edit. The switches can stay off. Leave IMM open, exit Icarus normally and confirm the amounts in Windows. Closing IMM before the game discards pending edits. A copy of Profile.json is kept in the profile’s IMM Backups folder. Steam Cloud can resync saves, so check your balances on the next launch.

## FreeBuild conflict

Close Icarus and refresh IMM. If prompted, approve the repair for UnlockTechWithoutMission 1.0. IMM saves the original PAK in `%LOCALAPPDATA%/Louxav/IMM/RemovedMods` and removes the known obsolete crafting table. Both mods remain separate.
