"""Portable asset bundling, integrity checks and safe media relinking."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import project_store

MAX_BUNDLE_BYTES = 512 * 1024 * 1024
MAX_ASSET_BYTES = 200 * 1024 * 1024
MAX_ASSETS = 500
ASSET_DIR = "assets"


def _reference_slots(config: dict):
    """Yield (container, key, human-readable label) for supported local media refs."""
    for key in ("audio", "music", "font"):
        value = config.get(key)
        if isinstance(value, str) and value.strip():
            yield config, key, key
    for scene_index, scene in enumerate(config.get("scenes", [])):
        for collection in ("objects", "background_objects"):
            for object_index, obj in enumerate(scene.get(collection, [])):
                if not isinstance(obj, dict):
                    continue
                value = obj.get("src")
                if isinstance(value, str) and value.strip():
                    label = f"scene {scene_index + 1} {collection}[{object_index}]"
                    yield obj, "src", label


def _is_remote(value: str) -> bool:
    lowered = value.strip().lower()
    return lowered.startswith(("https://", "http://", "data:", "blob:"))


def _resolve(value: str, base_dir: str | Path) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (Path(base_dir).expanduser() / path).resolve()


def inspect_assets(config: dict, base_dir: str | Path = ".") -> dict:
    """Return referenced local media grouped into available and missing entries."""
    project_store.validate_config(config)
    available, missing, remote = [], [], []
    for container, key, label in _reference_slots(config):
        value = container[key]
        if _is_remote(value):
            remote.append({"label": label, "path": value})
            continue
        resolved = _resolve(value, base_dir)
        item = {"label": label, "path": value, "resolved": str(resolved)}
        (available if resolved.is_file() else missing).append(item)
    return {"available": available, "missing": missing, "remote": remote}


def _safe_archive_name(name: str) -> str:
    """Reject absolute paths, traversal and platform-specific separators."""
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("Asset archive contains an unsafe path.")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("Asset archive contains an unsafe path.")
    return str(path)


def create_bundle(config: dict, output_filename: str, base_dir: str | Path = ".") -> bytes:
    """Build a self-contained ZIP with project.json and SHA-256-addressed media."""
    project_store.validate_config(config)
    bundled = copy.deepcopy(config)
    slots = list(_reference_slots(bundled))
    files: dict[str, bytes] = {}
    content_names: dict[str, str] = {}
    total = 0
    for container, key, label in slots:
        original = container[key]
        if _is_remote(original):
            continue
        path = _resolve(original, base_dir)
        if not path.is_file():
            raise ValueError(f"Missing media for {label}: {original}")
        size = path.stat().st_size
        if size > MAX_ASSET_BYTES:
            raise ValueError(f"Asset exceeds the 200 MB limit: {original}")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        archive_name = content_names.get(digest)
        if archive_name is None:
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", path.name).strip("._-")[:80] or "asset"
            archive_name = f"{ASSET_DIR}/{digest[:16]}_{safe_name}"
            content_names[digest] = archive_name
            files[archive_name] = data
            total += len(data)
        container[key] = archive_name
    if len(files) > MAX_ASSETS or total > MAX_BUNDLE_BYTES:
        raise ValueError("Project media exceeds the bundle limits (500 files / 512 MB).")
    project_payload = project_store.dumps(bundled, output_filename)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("project.json", project_payload)
        for name, data in files.items():
            archive.writestr(name, data)
        archive.writestr("asset_manifest.json", json.dumps({
            "format": "2d-animation-studio-assets",
            "version": 1,
            "assets": [{"path": name, "sha256": hashlib.sha256(data).hexdigest(),
                        "size": len(data)} for name, data in files.items()],
        }, ensure_ascii=False, indent=2).encode("utf-8"))
    payload = buffer.getvalue()
    if len(payload) > MAX_BUNDLE_BYTES:
        raise ValueError("Compressed project bundle exceeds the 512 MB limit.")
    return payload


def load_bundle(payload: bytes, destination_dir: str | Path) -> tuple[dict, str]:
    """Safely restore a project bundle; reject traversal, bombs and corrupt assets."""
    if not isinstance(payload, bytes) or len(payload) > MAX_BUNDLE_BYTES:
        raise ValueError("Project bundle is invalid or exceeds 512 MB.")
    destination = Path(destination_dir).resolve()
    asset_root = destination / ASSET_DIR
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Project bundle is not a valid ZIP file.") from exc
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ASSETS + 2:
            raise ValueError("Project bundle contains too many files.")
        names = set()
        expanded = 0
        for info in infos:
            name = _safe_archive_name(info.filename)
            if name in names:
                raise ValueError("Project bundle contains duplicate paths.")
            if name not in ("project.json", "asset_manifest.json") and not name.startswith(ASSET_DIR + "/"):
                raise ValueError("Asset archive contains an unexpected file.")
            names.add(name)
            expanded += info.file_size
            if info.file_size > MAX_ASSET_BYTES or expanded > MAX_BUNDLE_BYTES:
                raise ValueError("Project bundle expands beyond the allowed size.")
        if "project.json" not in names:
            raise ValueError("Project bundle is missing project.json.")
        config, filename = project_store.loads(archive.read("project.json"))
        manifest = {"assets": []}
        if "asset_manifest.json" in names:
            try:
                manifest = json.loads(archive.read("asset_manifest.json").decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("Asset manifest is invalid JSON.") from exc
            if manifest.get("format") != "2d-animation-studio-assets" or manifest.get("version") != 1:
                raise ValueError("Unsupported asset manifest version.")
        expected = {}
        for item in manifest.get("assets", []):
            path = _safe_archive_name(item.get("path", ""))
            if not path.startswith(ASSET_DIR + "/") or path not in names:
                raise ValueError("Asset manifest references a missing or unsafe file.")
            expected[path] = item
        asset_root.mkdir(parents=True, exist_ok=True)
        for name, item in expected.items():
            data = archive.read(name)
            if len(data) != item.get("size") or hashlib.sha256(data).hexdigest() != item.get("sha256"):
                raise ValueError(f"Asset integrity check failed: {name}")
            target = (destination / name).resolve()
            if asset_root not in target.parents:
                raise ValueError("Asset path escapes the project directory.")
            temporary = target.with_suffix(target.suffix + ".tmp")
            temporary.write_bytes(data)
            os.replace(temporary, target)
        # Every packaged reference must exist in the validated manifest.
        for container, key, _label in _reference_slots(config):
            value = container[key]
            if _is_remote(value):
                continue
            name = _safe_archive_name(value)
            if not name.startswith(ASSET_DIR + "/") or name not in expected:
                raise ValueError(f"Project references an asset absent from its manifest: {value}")
            container[key] = str((destination / name).resolve())
    return config, filename


def relink_reference(config: dict, label: str, new_path: str | Path) -> bool:
    """Replace one uniquely labelled reference with a selected local file."""
    matches = [(container, key) for container, key, item_label in _reference_slots(config)
               if item_label == label]
    if len(matches) != 1:
        return False
    path = Path(new_path).expanduser().resolve()
    if not path.is_file():
        raise ValueError("Selected media file does not exist.")
    matches[0][0][matches[0][1]] = str(path)
    return True
