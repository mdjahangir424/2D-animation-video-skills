# Bangla Animation Studio — Local MVP

A local Windows-friendly Streamlit interface around the existing Pillow/FFmpeg renderer.

## Requirements
- Windows 10 or 11
- Python 3.10+
- FFmpeg (both ffmpeg and ffprobe commands available in PATH)
- Internet for first dependency installation

## Run on Windows
1. Install Python and enable Add Python to PATH.
2. Install FFmpeg and add its bin directory to PATH.
3. Download or clone this repository branch.
4. Double-click run_windows.bat.
5. Open the local Streamlit address shown in the terminal (normally localhost port 8501).

The launcher creates a local virtual environment, installs requirements-app.txt, and starts the app.

## MVP workflow
Enter a Bengali or English story, upload narration, choose portrait or landscape, a background, character and shirt colour, optionally upload a Bengali font, then preview every scene, edit background, time, weather, camera or text, and generate and download the MP4.

The app splits the story into up to eight caption scenes and allocates scene duration by caption length across the narration duration. It creates a presenter, animated backgrounds, transitions, camera movement and audio-energy mouth movement.

## Known limitations
- Local MVP only; not yet a hosted website or multi-user service.
- Scene creation is template-driven; it does not semantically understand the story or generate custom AI characters/background artwork.
- Lip-sync follows audio energy unless the speech packages are installed. Optional phoneme timelines are estimates, not acoustic forced alignment or phoneme-perfect.
- Six preset characters are available, one presenter per video. Rich character choices, body acting, emotion detection and generated assets are future milestones.
- A Bangla font is bundled; Pillow complex-script shaping support is recommended.
