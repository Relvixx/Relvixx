# Profile asset provenance & maintenance

The profile is a custom, original editorial/blueprint design. Its text uses standard GitHub Markdown and small amounts of supported HTML for layout. It does not depend on remote badge services, animation generators, statistics widgets, or tokens.

| Asset | Source and scope |
| --- | --- |
| `assets/portfolio/hero.jpg` | Original AI-generated conceptual robotics illustration created for Rahul Chaudhari's portfolio. Not a photo of a fabricated or tested robot. |
| `assets/portfolio/otto-prototype.jpg` | Actual earlier prototype photo from [OTTO Vision Gesture Control](https://github.com/Relvixx/OTTO-Vision-Gesture-Control/blob/f8c5b24fd5d5652f034bdff5f040229803da3a00/assets/prototype.jpg). Original Git blob: `0456623ec37b57dc79ab14923b66da6606d643b3`. |
| `assets/portfolio/target-tracking-evidence.jpg` | Resized JPEG of the recorded [M2 detection output](https://github.com/Relvixx/Autonomous-Vision-Based-Target-Tracking-Robot/blob/d4da1bce1e425dcd7e842e9dbb1216d9e1f59a3d/experiments/m2/results/Green%20target%20on%20gray%20background_debug.png). Original Git blob: `6649b4be3e239f88e3fb7e3243bc494928c727f3`. The experiment used a controlled AI-generated image, not a live camera. |

The previous profile, five generated-widget workflows, and their legacy assets are preserved in [the legacy snapshot](https://github.com/Relvixx/Relvixx/tree/portfolio/profile-legacy-2026-12-28). The independent `output` branch was left untouched.

## Updating the profile

Edit `README.md` directly, keeping the identity and project status accurate. When adding visuals, use relative asset paths, meaningful alternative text, and optimized JPEG/PNG assets. Run:

```bash
python3 scripts/check_profile.py
```

The read-only CI checks local references, the asset budget, basic file signatures, accessibility labels and legacy automation markers. It does not access third-party services or verify live project behavior. Manual review is still required for content accuracy, external links and GitHub rendering.
