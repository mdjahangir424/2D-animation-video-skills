# Windows Installer

The Windows installer is built by the GitHub Actions workflow named Build Windows Installer.

## Build

1. Open the repository Actions tab.
2. Select Build Windows Installer.
3. Choose Run workflow on the feature/windows-installer branch.
4. Download the BanglaAnimationStudio-Windows-Installer artifact when the run succeeds.

A versioned build can also be triggered by pushing a tag such as windows-v1.0.0.

## Install and run

Run BanglaAnimationStudio-Setup-1.0.0.exe, complete setup, then launch Bangla Animation Studio from the Start menu or desktop shortcut. The installer bundles the application runtime and FFmpeg/FFprobe; users do not need to install Python or FFmpeg separately. Voice-sync packages and eSpeak NG are bundled too. The speech model (about 500 MB) downloads on the first use of voice-sync, so that run needs internet.

CI runs `BanglaAnimationStudio.exe --selfcheck` on the packaged app (Bengali phonemes, speech libraries, parallel render).

The application opens its local Streamlit interface in a browser at http://localhost:8501. It runs on the user's Windows PC; it is not a hosted website.

## Current MVP limitations

- Scene creation is template-driven from the supplied story; it does not yet generate original AI artwork or fully staged scenes.
- Mouth timing is estimated from speech recognition, not phoneme-perfect lip-sync.
- The packaging workflow must pass on GitHub Actions and the installed app still needs a real Windows end-to-end render test before calling the installer production-ready.
