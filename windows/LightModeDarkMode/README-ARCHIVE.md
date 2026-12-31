# LightModeDarkModeToggle

_Note: Written by Claude (claude-sonnet-4-6) on 26 May, 2026, for Alex Larkin_

_Copyright © 2026 SIL Global_

_SPDX-License-Identifier: MIT_

Toggles Windows 11 between Light Mode and Dark Mode for both apps and the system UI. Optionally applies a preset accent color to the taskbar and title bar in dark mode. Changes take effect immediately — no sign-out or restart required.

---

## Requirements

- Windows 11
- PowerShell 5.1+
- [`powershell-yaml`](https://github.com/cloudbase/powershell-yaml) module

Install the module once with:

```powershell
Install-Module powershell-yaml -Scope CurrentUser
```

---

## Setup

### 1. Data file setup

On first run, the script auto-creates `Config\LightModeDarkModeToggle.yaml` with safe defaults (`Config\LightModeDarkModeToggle.yaml.template` documents the same schema and is what the script copies from - edit the live `.yaml`, not the template, unless you're changing the shared defaults).

To find your accent color value:

1. Pick an accent color in **Windows Settings → Personalization → Colors**.
2. Run in PowerShell:
   ```powershell
   (Get-ItemProperty "HKCU:\SOFTWARE\Microsoft\Windows\DWM").AccentColor
   ```
3. Paste the result into `accent_color` in your config file.

`dark_mode.use_accent_color` / `light_mode.use_accent_color` control whether that color is applied to the taskbar/title bar when entering the respective mode.

### 2. Keyboard shortcut

1. Right-click the desktop → **New → Shortcut**.
2. In the **Target** field, paste (editing the path to match where the script lives):
   ```
   powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\full\path\to\LightModeDarkModeToggle.ps1"
   ```
   > Tip: in File Explorer, hold **Shift** and right-click the `.ps1` file, then choose **Copy as path** to get the quoted path.
3. In the **Start in** field, paste just the folder path (no filename).
4. Name the shortcut and click **Finish**.
5. Right-click the shortcut → **Properties → Shortcut tab** → click in **Shortcut key** → press your desired key (e.g. `E` becomes `Ctrl+Alt+E`). Click **OK**.
6. The shortcut **must stay on the Desktop or in the Start Menu** for the hotkey to work globally. Moving it to a regular folder silently disables the hotkey.

---

## Troubleshooting

### Some apps don't switch

The toggle changes Windows' system-wide theme settings. An app only follows them if its own theme option is set to match the system. If some apps stay light or dark after toggling, open that app's settings (usually under **Appearance**, **Theme**, or **General**) and set the theme to **Use system setting** (sometimes called **System default** or **Follow system**). Apps already open may need a moment to react, and a few older apps only check the setting at startup, so restart them if needed.

### Hotkey flashes a window but nothing happens

If the hotkey flashes a window but nothing happens, the script is likely erroring silently. Temporarily edit the shortcut's Target field, replacing `-WindowStyle Hidden` with `-NoExit`:

```
powershell.exe -NoExit -ExecutionPolicy Bypass -File "C:\...\LightModeDarkModeToggle.ps1"
```

This keeps the window open so you can read the error. Change it back to `-WindowStyle Hidden` once resolved.

---
