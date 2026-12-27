# NG-13 — Project asset management and media relinking

The Studio can now create a portable ZIP bundle containing the versioned project JSON and its referenced local media.

## Supported references

- Top-level `audio`, `music`, and `font` paths.
- `src` paths in scene `objects` and `background_objects` (including image objects).
- HTTP(S), data and blob URLs are left as external references and are not downloaded.

## Studio workflow

1. Open a project JSON or a previously exported project ZIP.
2. Review the media status in **মিডিয়া ও অ্যাসেট**.
3. For each missing local file, select its replacement and choose **মিডিয়া রিলিংক করুন**.
4. When every local reference is available, choose **সম্পূর্ণ প্রজেক্ট + মিডিয়া ডাউনলোড (.zip)**.
5. On another computer, open that ZIP using the Studio's project-open control. The assets are restored into the project's private working directory and paths are rewritten to the restored files.

The JSON-only export remains available for projects whose media is managed separately.

## Bundle format and safety

A ZIP contains `project.json`, `asset_manifest.json`, and files under `assets/`. The manifest records SHA-256 and byte size. Identical media files are stored once. Import validates the ZIP paths, supported project schema, file counts, expanded sizes, and each asset checksum before accepting references. Extraction is performed file-by-file; archive paths are never passed to a generic ZIP extraction routine.

Limits: 512 MB total bundle, 200 MB per asset, and 500 asset files. Missing local references prevent complete bundle export. External URLs remain external. This increment does not download remote media, embed fonts installed by the operating system, or provide a full media library/catalogue. The Streamlit app keeps working files in a temporary local directory; long-term project-folder persistence and cloud sync are later work.

## Programmatic use

```python
import asset_manager

report = asset_manager.inspect_assets(config, base_dir=".")
bundle = asset_manager.create_bundle(config, "story.mp4", base_dir=".")
restored_config, output_name = asset_manager.load_bundle(bundle, "restored_project")
asset_manager.relink_reference(config, "audio", "assets/narration.wav")
```

Run `pytest -q tests/test_asset_manager.py` to exercise round-trip packaging, missing-file reporting, path traversal rejection, checksum validation, duplicate deduplication and relinking.
