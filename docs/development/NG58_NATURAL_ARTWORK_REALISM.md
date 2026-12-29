# NG-58 — Natural artwork realism

## Priority and scope

NG-58 prioritizes the perceived quality of the complete 2D image before additional feature expansion. Characters, animals, props and environments should look deliberately illustrated, anatomically coherent and stable during animation. Automated checks are necessary but do not replace visual review.

## Human character anatomy

- Replace the former circular hand marker with a hand silhouette aligned to the forearm.
- Draw a tapered palm, four separately readable fingers with staggered lengths, and an opposing thumb.
- Extend the index finger for the existing `point` pose; keep the other fingers shorter.
- Reduce hand width in profile view so it reads as a side silhouette.
- Preserve existing action pose coordinates, arm rig, held-object support, presets, scene schema, lip-sync and camera behavior.
- Continue with proportion and articulation improvements for shoulders, elbows, wrists, hips, knees, ankles, feet and facial structure. The current facial pass slightly reduces oversized eye proportions, adds a restrained upper eyelid contour, and clarifies the nose bridge, tip and nostrils; native-size visual review is still required across all presets and expressions. Front and profile neck silhouettes taper beneath the head and widen into the upper chest, with a restrained collar transition; renderer regression coverage checks both views. A first front-view facial pass now uses a symmetric cheek-to-jaw skull contour and reduces the oversized eye-to-face ratio; profile-face refinement and native-resolution visual review remain open.

## Animals

Each supported species needs a recognizable species-specific silhouette, joints, appendages, surface details and locomotion. Avoid applying a single generic quadruped design to dog, cat and goat. Validate idle and walk poses at native render size.

## Environments and props

Improve layered perspective, depth, scale, material cues and natural variation for grass, foliage, roads, shops, houses, boats, rivers and water. Scenes should include coherent foreground, middle-ground and background layers and avoid obvious repeated primitive patterns.

## Visual benchmark and acceptance

- Human: front and profile hands and shoes, point/wave/hold gestures, multiple character presets and close-up/wide framing.
- Animals: every supported species in idle and walk poses.
- Environment: rural/urban scenes containing grass, road, shop, river and boat.
- Run Python CI and the existing 60-second E2E workflow on the feature branch/PR.
- Inspect native-resolution frames and motion contact sheets manually; green CI alone is not visual sign-off.
- Keep the renderer backward-compatible and offline-capable.

## Current implementation progress

- [x] Replace circular hand markers with a palm/finger/thumb silhouette in front and profile views.
- [x] Add a regression test comparing neutral, pointing and profile hand silhouettes.
- [ ] Review rendered hand samples at native resolution and tune proportions/overlap.
- [x] Add a distinct curled-finger grip for held props in front and profile views, including a composite-render regression test that verifies fingers overlap a held book; native-resolution contact review remains open.
- [x] Add a tapered, symmetric front-view skull silhouette and reduce oversized front-view eye proportions with geometry regression coverage.
- [x] Replace oval foot markers with shaped front/profile shoe silhouettes and add regression coverage.
- [x] Replace the box-like front torso with a symmetric shoulder-to-waist-to-hip contour and add geometry regression coverage for the narrower waist and deterministic sway offset. Native-resolution visual review and broader full-body proportion tuning remain open.
- [ ] Improve full human anatomy and full-body proportions; review faces at native resolution across presets and expressions.
- [x] Add distinct dog/cat/goat tail silhouettes, muzzle details and goat beard/horn cues.
- [x] Add render and species-silhouette regression tests for supported animals.
- [ ] Improve full-body species proportions, jointed gait and fur/feather/scale detail.
- [x] Add varied foreground grass blades to park and village environments.
- [x] Add layered river color bands and moving water highlights.
- [x] Add environment render/determinism/river-motion regression tests.
- [x] Add a dimensional house prop with a shaded side wall, layered roof planes, framed windows, door panel and foundation; cover its distinct materials with a regression test.
- [x] Add dimensional market stalls with sloped striped canopies, timber supports, counter fascia, separate produce baskets and fruit highlights; cover materials and determinism with regression tests.
- [ ] Improve road/shop/boat perspective, materials and prop detail; review the house and market props at native resolution in rendered scenes.
- [ ] Complete cross-scene visual consistency review.

## Storage and workflow constraints

- Feature branch only until explicit merge approval.
- Python CI and 1-minute E2E only; do not generate 5-minute MP4 artifacts unless explicitly requested.
- Never trigger E2E rendering on pushes to `main`.
