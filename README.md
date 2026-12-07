# VAULT X — native build starter
This is modified source, not compiled software. No personal vault is included.

## Build without installing Python on your computer
Create a private GitHub repository, upload the contents of this directory including the hidden .github folder (use Git or a GitHub client if browser upload omits hidden files). In Actions, select Build VAULT X, Run workflow. Download the three artifacts when successful; extract each artifact ZIP. Runner availability and account minutes may vary. Builds have not been executed here.

## Local build (developers only)
Windows: Python 3.12 x64 and Inno Setup 6 on PATH; run build_windows.bat.
Mac: native Python 3.12 for the target architecture; run bash build_macos.sh. Separate native builds for Intel and Apple Silicon. Output in release/.

## Limitations
Mac global hotkeys, autofill, OTP auto-typing and OS session lock integration are not implemented; manual credential copying and inactivity lock remain. Login launch uses a per-user LaunchAgent, takes effect on next login, and assumes the app stays at its installed path. Existing startup behavior prompts for master password even with --background. Mac builds are not Developer ID signed/notarized; Gatekeeper may block them. Windows installer is unsigned. Native tests required before real passwords are used. Original encryption format is unchanged, not independently security audited. Keep original vault backup. To migrate, close the app and copy your existing vault.dat to ~/Library/Application Support/OfflinePasswordSaver/ on Mac or %APPDATA%/OfflinePasswordSaver/ on Windows; never overwrite an existing vault without backup. Do not upload vault.dat to GitHub.

## Test checklist
On each architecture: install, launch without console, create disposable vault, add/edit/copy credentials, restart and unlock, backup, inactivity lock, tray/menu bar, login startup, uninstall/reinstall. On Windows also test shortcuts and autofill with dummy credentials. Verify existing vault compatibility with a backup copy. Do not use real credentials until tests pass.
