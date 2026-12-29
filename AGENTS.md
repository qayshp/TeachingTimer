# Working on Session Clock

Session Clock is a Watch-first teaching clock. The optional iPhone app handles
offline guides, diagnostics and [opt-in song timing](docs/OPTIONAL_COMPANION.md#optional-song-countdown-on-the-prototype-branch).
Keep the clock and class controls usable when timing is off, unavailable or
stale. Start with [current evidence](DEVELOPMENT_STATUS.md)
and [how to resume](docs/README.md#resume-work), then follow the link for the
task. [Contributing](CONTRIBUTING.md) covers setup, build commands, style,
licensing and the same boundaries for human contributors.

The repository and Xcode project retain the name TeachingTimer. For a new
public name follow [distribution identity](docs/TESTFLIGHT_PREPARATION.md#identities-and-packaging).

## Preserve these invariants

- Keep scheduled class time, runtime intent, the live WatchKit session and
  one-minute Count distinct. Use wall time for the clock and schedule,
  monotonic deadlines for Count. Stop session keeps the class and Count.
  End class cancels both session and Count. Respect saved Stop on relaunch.
- Keep the one-second clock timeline local to the timer page. Draw future
  frames using their requested dates. Keep native Now Playing independent.
  Preserve the timer's native companion volume control and immediate Crown
  return from media. A focus request cannot establish audio delivery.
- Keep private data out of Git, issues and CI. Use synthetic fixtures.
  [Request evidence privately](docs/LOCAL_ARTIFACTS.md#when-evidence-is-missing).
  Coordinate real devices, playback and diagnostic collection with the owner.
  Distribution signing, publishing and submissions require authorization. An app change
  merged to `main` can publish to the private Maintainer group automatically.

## Verify and leave a continuation point

- Run `python3 scripts/check-repository.py` and `sh scripts/check-tools.sh`
  from the Git root. Add `sh scripts/check.sh` for Swift work. Follow the
  [verification matrix](CONTRIBUTING.md#which-checks-to-run) for builds,
  Simulator checks and unsigned archives. State which checks actually ran.
- Update affected docs in the **same change**. Record decisions, rationale,
  failed approaches and remaining uncertainty in the relevant guide. Keep
  significant dated results and source revisions in [status](DEVELOPMENT_STATUS.md),
  task details in issues and agreed ordering in the [roadmap](docs/ROADMAP.md).
  Leave the next check, its success condition and any access needed.
- Link new guides from the [index](docs/README.md). Preserve dated evidence
  and mark superseded procedures. Routine changes only need affected pages.
  Use the [milestone review](docs/README.md#milestone-review) for broader audits.

## Simulator runtime policy

- Create or boot Simulators only when needed for the current task. Do not
  repopulate the deleted device matrix merely to restore historical test IDs.
- Before creating or choosing a test device, query the selected Xcode and its
  available runtimes. Use the newest available compatible iOS and watchOS runtime
  for each platform; inspect the build and supported device types when multiple
  runtimes share a version. A device-specific runtime is not a general replacement.
- Resolve device identifiers live. Do not reuse historical UUIDs or pin new
  devices to old runtime versions from scripts, notes, screenshots or prior runs.
- If the newest required runtime is unavailable or incompatible, report that
  condition before falling back to an older one. Historical comparisons on an
  older OS require an explicit test purpose. Preserve original OS/build labels
  on existing evidence.
- Prefer the current selected Xcode's SDKs for new builds. Do not change physical
  devices or install developer platforms merely to satisfy a Simulator check.
