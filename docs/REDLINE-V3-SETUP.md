# REDLINE V3 — install and maintain

This is an original robotics-first README, not a copy of a licensed template.
The ZIP contains a deployable README, five animated designs (dark and light variants), non-animated PNG companions,
a Python renderer, a test suite, and one GitHub Actions workflow.

## 1. Preview before replacing your existing README

Open the separate REDLINE-V3-Preview.html in Chrome or Firefox. Motion can be paused.
The preview includes a clearly marked illustrative telemetry/activity snapshot. The ZIP
instead contains "awaiting first sync" panels; no demo counts will be published.
The portrait is an optical-target placeholder until the first public avatar refresh. All visuals have transparent backgrounds; dark mode uses Arctic White and glowing red, and light mode substitutes black ink for white text.

## 2. Install through a review branch (Ubuntu)

After saving the ZIP to Downloads, run:

```bash
ZIP="$HOME/Downloads/REDLINE-V3-Source.zip"
test -f "$ZIP" || { echo "Set ZIP to the actual downloaded file path"; exit 1; }
REVIEW="$(mktemp -d "$HOME/Relvixx-REDLINE-V3-XXXXXX")"
gh repo clone Relvixx/Relvixx "$REVIEW/profile"
cd "$REVIEW/profile"
BRANCH="portfolio/redline-v3-$(date +%Y%m%d-%H%M%S)"
git switch -c "$BRANCH"
unzip -o "$ZIP" -d .
git status --short
git diff -- README.md
```

Check the file list. If satisfied:

```bash
git add -- README.md assets/redline-v3 scripts/redline_v3.py scripts/test_redline_v3.py .github/workflows/redline-v3.yml redline-v3.json requirements-redline.txt docs/REDLINE-V3-SETUP.md
git diff --cached --stat
git commit -m "feat: upgrade profile to REDLINE V3"
git push -u origin "$BRANCH"
gh pr create --repo Relvixx/Relvixx \
  --base "$(gh repo view Relvixx/Relvixx --json defaultBranchRef --jq .defaultBranchRef.name)" \
  --head "$BRANCH" --title "REDLINE V3 profile redesign" \
  --body "Original animated robotics portfolio, fixed-grid ASCII identity, public metadata telemetry and public event scanner."
```

Open the PR, inspect the README on the branch, compare the changes, and merge only if happy.
The existing README stays on the default branch until that merge.
Do not use force push, delete old assets, or grant a personal access token.

## 3. Activate the daily workflow

1. In GitHub, open Relvixx/Relvixx, Settings > Actions > General.
2. Ensure workflows and GitHub-owned actions are allowed. The workflow declares
   only contents: write, for committing the generated image files. An organization
   or branch rule can still prevent the push.
3. After merging the PR to the default branch, open Actions > Refresh REDLINE V3.
4. Use Run workflow, choose the default branch, and click Run workflow again.
5. Open the run. Verify the Generate public-data visuals and Commit changed generated assets
   only steps pass. Then reload the profile. Caching may delay visible image changes.
6. The normal schedule is 03:17 UTC (08:47 IST) each day, plus manual Run workflow anytime.
   Scheduled jobs can be delayed and can be disabled by GitHub after long inactivity.
   Re-enable the workflow if GitHub disables it.

No PAT, no GitHub secret, no paid service, and no external stats widget are needed.
The normal standard runner for a public repository is free subject to GitHub's terms.
A failure while fetching data or rendering leaves the old tracked images intact,
and the workflow will fail without committing partial output. On a protected default
branch a bot push may need an approved rule change, or manual local generation and review;
do not disable branch protection just for this workflow.

The public events endpoint is limited to recent events (30 days and up to 300 events)
and may be delayed. The activity chart is **not** the native GitHub contribution count,
does not show private events, and intentionally excludes activity in Relvixx/Relvixx.
If the API return reaches 300 events, the chart marks the observed count with an asterisk.
It shows a partial current UTC day; the daily refresh is not streaming.
Telemetry uses public repository metadata, not a simulation of connected hardware or CI status.
The verification figures describe prior project milestones, not newly run tests of the robot.

## 4. Update your ASCII portrait — easiest route

Update your GitHub profile photo using your account settings, then open
Actions > Refresh REDLINE V3 > Run workflow. The script downloads only the **public**
GitHub avatar, resizes/crops it, converts it to a fixed 44×24 character grid,
assigns the original REDLINE white/red palette, and regenerates the dark/light hero GIF and PNG assets.
The original profile-photo file is not added to the repository.

Every glyph is placed at a fixed pixel coordinate in a 1200×440 image. No ASCII text is
left to GitHub's Markdown layout or browser font reflow.

## 5. Automatic portrait is the selected mode

You do not need to upload a photo to the repository or configure a secret. The default
redline-v3.json uses the public GitHub avatar. To update it, change the profile photo,
then either manually trigger the workflow or wait for the next scheduled run.
The original public avatar image is read into memory and never committed.
The next refresh will update both theme variants automatically.

## 6. Test and troubleshoot

```bash
cd scripts
python -m unittest -v test_redline_v3.py
```

The renderer stores static PNG companions alongside five GIF designs in both dark and light variants. They are linked from the
README for anyone who prefers less motion. An HTML preview can pause animation;
a GitHub README's GIFs cannot be paused by an embedded custom button.

API rate limiting, a disabled workflow, branch protection, and image caching can delay or
prevent updates. Check the workflow logs before editing or granting broader permissions.
Official docs:
- https://docs.github.com/en/actions/concepts/security/github_token
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/rest/activity/events#list-public-events-for-a-user
- https://docs.github.com/en/actions/concepts/billing-and-usage
