# NG-12 — Windows Animation Studio foundation

This milestone starts the desktop-studio product layer without changing the renderer or existing story workflow.

## Included in the first increment

- A versioned `.json` project container with a format identifier and schema version.
- Portable scene configuration save/load, preserving Bengali UTF-8 text and scene metadata.
- Validation of dimensions, frame rate, scene count and duration before loading.
- Safe download filenames and a 20 MB project-file limit.
- A scene timeline overview with cumulative start/end times and per-scene duration.
- Existing scene preview and per-scene editing remain available.

## Save and reopen

Use **Project → Save project** to download a `.json` project file. Use **Project → Open project** to load it later. Referenced audio, font and image assets are not embedded in this first format version; if a project references temporary uploaded media, keep the original media file available and relink it in a later asset-management milestone.

## Current limitations

The timeline in this increment is a scene-level overview, not yet a drag-and-drop multi-track editor. It does not move keyframes or change scene timing. The Streamlit application remains the current desktop UI shell; native window packaging, timeline interactions, preview transport, and real Windows installation tests are subsequent NG-12 work.
