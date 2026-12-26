# Install and run the target PC check

This guide explains how to find out whether the legacy Windows 10 PC can run
the AEX app. It closes [task 1](../backlog/tasks/task-1%20-%20Confirm-the-target-PC.md)
("Confirm the target PC").

## What you need

- The target Windows 10 PC.
- A USB stick, or any way to copy a file onto it (email, network share).
- About 2 minutes.

No administrator password is needed. The script only reads system information;
it changes nothing.

## The script

[`scripts/check-target-pc.ps1`](../scripts/check-target-pc.ps1) is a PowerShell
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
   AEX app - target PC check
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
[AEX-design-decisions.md](../AEX-design-decisions.md), in the "Open questions"
section. Then update the Qt binding decision (PySide6 or PyQt5) in the same
file and in [AGENTS.md](../AGENTS.md).

If the verdict says PyQt5, that decision is now made. If it says PySide6, the
next step is a hello-world PySide6 window on this PC to confirm Qt 6 works with
the installed graphics drivers.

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
