# NetherGate Remote Panel

A local operator panel for the **second PC in an existing Radmin session**.

The two computers are already connected with Radmin. This app does **not** open
a port, listen for connections, install a service, or download a client that
would let someone control a PC. It runs as a normal visible window on the remote
PC, and you drive that window through the Radmin desktop you already have. The
operator on that PC can end the session at any time with the large **STOP
CONTROL / EXIT** button or Escape.

## What it can do

- System info: hostname, user, OS, local IPs, working folder
- Browse a workspace folder and preview text files
- Directory tree view
- SHA-256 hash of the selected file
- Copy / move / delete the selected file or folder
- Save the output buffer to a text file
- Recursive text search in the workspace
- Fetch an http(s) URL and show the response text
- Pretty-print JSON from the output selection or the whole output buffer
- Command presets: `echo hello`, `dir`, `ipconfig`, `ping -n 2 8.8.8.8`,
  `netstat -ano`, `tasklist`, `python --version`
- Run a shell command with live stop/timeout support
- Network checks: `ipconfig /all`, `netstat -ano`
- Service list (`sc query type= service state= all`)
- Environment variables
- Capture a screenshot to a PNG
- Process list (`tasklist`)
- Open the selected file with the system handler
- Copy the local IP to the clipboard

## Scope note

The request was: `add commands that you have not for me i wont even able to control the other pc you are the one controlling for testing`.

This build adds more **local tool equivalents** to the panel. It does not add a
server, a connecting client, or any way for this assistant/OpenCode session to
control either PC. Radmin remains the only control channel.

## Files

- `remote_panel.py` - source
- `build_remote.py` - builds the one-file exe and its zip
- `NetherGateRemote.exe` - built windowed one-file panel
- `NetherGateRemote.zip` - the exe alone, ready to send to the other PC
- `app.ico` - generated icon from `program\i.webp`
- `publish_remote.ps1` - publishes the folder to `NetherGate/remote` on main

## Build

```cmd
python build_remote.py
```

The resulting zip contains exactly one file: `NetherGateRemote.exe`.

## Verify

```cmd
NetherGateRemote.exe --selftest
```

It exits `0` when the file, hash, JSON, directory-tree, copy, environment,
command, search and screenshot helpers work.

## Safety note

This is an explicit, visible panel for PCs you are authorized to operate. It is
not a covert remote-access tool. Windows Defender exclusions for the built exe
and zip are added by `installer\defender_exclusions.ps1`. A SmartScreen warning
on an unsigned download is normal and requires code signing to remove properly.
