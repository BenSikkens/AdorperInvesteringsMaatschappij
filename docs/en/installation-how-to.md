# Install the app and check the target PC

This guide explains how to find out whether the legacy Windows 10 PC can run
the AI-mij app, and then how to install the app on it when all you have is the
GitHub repository. The first part closes task 1 ("Confirm the target PC", in
`backlog/tasks/`, which is local only); the rest covers the installer and what to
report back (tasks 24, 25 and 32).

## What you need

- The target Windows 10 PC.
- A USB stick, or any way to copy a file onto it (email, network share).
- About 2 minutes.

No administrator password is needed. The script only reads system information;
it changes nothing.

## The script

[`scripts/check-target-pc.ps1`](../../scripts/check-target-pc.ps1) is a PowerShell
script. PowerShell is built into Windows 10, so nothing needs installing.

It reports four things:

| What | Why it matters |
|---|---|
| Architecture (32-bit or 64-bit) | PySide6 is 64-bit only. A 32-bit PC needs PyQt5 instead. |
| Total RAM | Helps judge whether the PC can handle Qt and large charts. |
| Windows 10 version and build | Qt 6 needs Windows 10 1809 (build 17763) or newer. |
| Verdict | A plain-language recommendation: PySide6 or PyQt5. |

## Run it on the target PC

1. Copy `check-target-pc.ps1` onto the PC (for example to `C:\Temp\`).
2. Open the Start menu, type `PowerShell`, and open **Windows PowerShell**.
3. Paste this command, replacing the path if you used a different folder:

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\Temp\check-target-pc.ps1
   ```

   The `-ExecutionPolicy Bypass` flag is needed because PowerShell scripts are
   blocked by default. It only applies to this one run; it changes no settings.

4. Read the output. It looks like this:

   ```
   AI-mij app - target PC check
   =========================

   Operating system : Microsoft Windows 10 Pro
   Version          : 22H2 (build 19045)
   Architecture     : 64-bit
   Total RAM        : 8.0 GB

   Verdict
   -------
   64-bit Windows 10 build 19045 - PySide6 (Qt 6) should work.
     Next step: install a hello-world PySide6 window to confirm.
   ```

## Record the result

Write the four values (architecture, RAM, Windows version, build) into
[AEX-design-decisions.md](../../AEX-design-decisions.md), in the "Open questions"
section. Then update the Qt binding decision (PySide6 or PyQt5) in the same
file and in [AGENTS.md](../../AGENTS.md).

If the verdict says PyQt5, that decision is now made. If it says PySide6, the
next step is a hello-world PySide6 window on this PC to confirm Qt 6 works with
the installed graphics drivers.

## Get the installer from GitHub

The installer is built by GitHub (the `build` workflow, see [Building](building.md)), so with only the GitHub repository you download it from there. Do this on any PC with a browser; the file is about as large as the program (several hundred MB zipped).

1. Open the repository on GitHub, then the **Actions** tab, then the workflow **build**.
2. Open the latest run on `main` with a green tick. If the latest run is red, or there is none, press **Run workflow** (branch `main`) and wait about 10 minutes. If it fails, open the run and keep the log of the failing step.
3. Scroll to **Artifacts** at the bottom and download **AI-mij-Setup**. GitHub asks you to sign in to download artifacts, and an artifact expires after 90 days by default, so run the workflow again if it is old.
4. Unzip it. Inside is `AI-mij-Setup-<version>.exe`. Copy it to the target PC.

If the installer is blocked, download the artifact **AI-mij-windows** instead: the plain program folder. Unzip it anywhere and start `AI-mij.exe`, with no install. That also tells you whether the app runs at all, apart from the installer.

## Install the app

1. Double-click the setup file. Windows may show a blue **SmartScreen** warning because the installer is not signed. Click **More info**, then **Run anyway**. If an antivirus program quarantines the file, write down which one and what it says (task 25).
2. No administrator password is needed. The app goes to `%LOCALAPPDATA%\Programs\AI-mij`, with a Start menu entry **AI-mij** and an optional desktop shortcut (unticked). If an older version called AexApp is installed, this replaces it and keeps its folder, `Programs\AexApp`; your data is kept.
3. Leave "Start AI-mij" ticked on the last page, or start it from the Start menu.

## First start

- The installer from GitHub has no pre-filled database (the data is for personal use only, see [Building](building.md)), so a welcome screen offers to download the whole history of every instrument. The PC needs internet for this, and it takes a while. Press "Download history" and let the progress bar finish.
- After that the app works offline on the stored data and catches up on the missing days at every start.
- Your data is in `%APPDATA%\AexApp`: `prices.db`, `settings.json` and `aexapp.log`. Paste that path into the address bar of Explorer to open it. The installer never touches this folder.

## What to check and report

1. The start page opens. Press **Indices**, then **AEX**: the table fills with prices.
2. Double-click a stock: a chart window opens with candles and volume.
3. Press "Advanced" and tick a few indicators: they draw and the window stays responsive.
4. Close the app and open it again: the choices are still there.
5. Upgrade: when a newer installer exists, run it over the old one. The stored history is still there.
6. Uninstall from Settings, Apps, **AI-mij**. At the end it asks "Also remove your stored prices, settings and log?" with **No** as the default. Answer No and check that `%APPDATA%\AexApp` is still there.

Report back (this closes tasks 1, 24, 25 and 32):

- The four values from the PC check.
- Whether a SmartScreen or antivirus warning appeared, and from which product.
- Whether steps 1 to 4 worked, with any error text or a screenshot.

## Troubleshooting

**"Execution of scripts is disabled"**
: Use the `-ExecutionPolicy Bypass` flag as shown above.

**"The term 'Get-CimInstance' is not recognized"**
: This PC may have PowerShell 2.0. Run this instead:

  ```powershell
  powershell -ExecutionPolicy Bypass -Command "systeminfo"
  ```

  Look for "System Type" (architecture) and "OS Name" (version). Write those
  two values down; RAM is listed under "Total Physical Memory".

**The charts are blank or garbled**
: Tick "Software rendering (for old graphics drivers)" in the main window and restart the app.

**The app does not start**
: Start `AI-mij.exe` from `%LOCALAPPDATA%\Programs\AI-mij`, then read the last lines of `%APPDATA%\AexApp\aexapp.log`. Report them with the Windows build number from the PC check.

**The first download stops or fails**
: Check the internet connection and press "Update now" in the main window to continue. Yahoo may limit requests; wait a few minutes and try again. The app keeps working on what is stored.
