# NG-36 — Camera-aware Decoded Lip-Sync QA

## Purpose

Improve NG-35's decoded mouth/audio analyzer by projecting each character's estimated mouth region through scene pan, active shot framing, and animated camera pan/zoom for every sampled frame. Profile-view mouth placement is shifted toward the character's facing side.

## Validation

Synthetic tests cover camera pan/zoom projection and profile-facing mouth placement. CI and representative real voiced MP4 review are required before treating this milestone as validated.

## Limitations

The projection follows renderer pan, shot, and camera transforms, but profile head lean/nod and arm/prop occlusion remain approximate. The mouth-palette detector is renderer-specific. Audio RMS correlation does not identify phonemes or prove perceptually correct lip-sync. Human review of a real voiced render remains required.
