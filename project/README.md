# Robust dynamic-scene AR on edge hardware, built on NGD-SLAM

Course project, Computer Vision (Fall 2026), FAST NUCES, Department of AI & Data Science.

Team:
- Muhammad Huzaifa Khalid (23i-2508)
- Ismail Kashif (23l-2549)
- Saneed Ullah (23i-2568)

## Goal

Reproduce **NGD-SLAM** (Zhang, Bujanca, Luján, *"NGD-SLAM: Towards Real-Time Dynamic SLAM without GPU"*, IROS 2025) on CPU-only edge hardware, analyse failure modes under dynamic scenes and fast camera motion, implement tracking-loss and masking improvements in an isolated build, and layer depth-tested AR rendering on top.

## Planned Structure

- `baseline/`: upstream NGD-SLAM configuration and headless/mask instrumentation
- `improved/`: tracking-loss recovery, attached-object masking patches, and monocular depth exploration
- `eval/`: dataset verification, timestamp association, stress-test generation, and multi-run metrics
- `ar_viewer/`: surface anchoring, occlusion, lighting, shadow, and live demo app
- `scripts/`: WSL2 Ubuntu setup, dataset downloaders, and batch evaluation runners
- `docs/`: dataset documentation, report, and presentation slides
