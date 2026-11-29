# NetherGate Remote Panel

A local operator panel for the **second PC in an existing Radmin session**.

The two computers are already connected with Radmin. This app does **not** open
a port, listen for connections, or install a service. It runs as a normal window
on the remote PC, and you drive that window through the Radmin desktop you
already have. The operator on that PC can end the session at any time with the
large **STOP CONTROL / EXIT** button or Escape.

## What it can do

- System info: hostname, user, OS, local IPs, working folder
- Browse a workspace folder and preview text files
- Save the output buffer to a text file
- Search text recursively in the workspace
- Run a shell command with live stop/timeout support
- Capture a screenshot to a PNG
- Show the process list (`tasklist`)
- Open the selected file with the system handler
- Copy the local IP to the clipboard

## Files

- `remote_panel.py` - source
- `build_remote.py` - builds the one-file exe and its zip
- `NetherGateRemote.exe` - built windowed one-file panel
- `NetherGateRemote.zip` - the exe alone, ready to send to the other PC
- `app.ico` - generated icon from `program\i.webp`

## Build

```cmd
python build_remote.py
```

The resulting zip contains exactly one file: `NetherGateRemote.exe`.

## Verify

```cmd
NetherGateRemote.exe --selftest
```

It exits `0` when the file, command, search and screenshot helpers work.

## Safety note

This is an explicit, visible panel for PCs you are authorized to operate. It is
not a covert remote-access tool. Windows Defender exclusions for the built exe
and zip are added by `installer\defender_exclusions.ps1`. A SmartScreen warning
on an unsigned download is normal and requires code signing to remove properly.
