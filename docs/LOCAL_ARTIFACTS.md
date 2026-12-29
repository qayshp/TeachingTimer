# Local artifacts and evidence

A fresh checkout normally has no `work/` or `outputs/` directory. Both are
[ignored by Git](../.gitignore) and local to each checkout. Ignoring a path
provides no access control or backup. Keep original journals, sysdiagnoses,
signed builds, raw captures and inventories private. Ordinary
[development checks](../CONTRIBUTING.md#which-checks-to-run) need none of them.

Run commands from the directory containing `TeachingTimer.xcodeproj`. Treat
paths in older incident notes as records of where evidence was collected.
Cloning the repository or switching worktrees does not copy those files.
For source that used to exist only in local experiment folders, first try
[recovering the archived experiments](DIAGNOSTIC_TOOLING.md#recovering-history).
The December 29 source archive excludes original device evidence, local
signing profiles, private automation, generated products and Apple's own
[workout sample](MEDIA_PROGRESS_INCIDENT_2026-11-19.md).

## When evidence is missing

1. Check [development status](../DEVELOPMENT_STATUS.md) and the
   [documentation index](README.md) for a dated finding, source revision,
   build or workflow run. For repeatable checks, use the
   [automation guide](AUTOMATION.md) and record a new result separately.
2. If an original matters, contact the maintainer privately through
   [support](../SUPPORT.md). Identify the incident or run, build, question
   and smallest useful excerpt. Request a redacted summary or a check on the
   original machine first. Avoid requesting a whole device archive or folder.
3. If the owner agrees to share an artifact, confirm the recipient and
   private transfer method. Keep originals unchanged and inspect a copy.
   Check the manifest, size and digest where available. Review derived
   excerpts for names, identifiers, timestamps, paths and account data
   before sharing. Never request credentials or signing keys.
4. Record what you inspected, what the earlier report established and what
   remains unverified. If the original is unavailable, cite the dated finding
   and say so. A missing local file says nothing about the original outcome.

## Where to keep new work

Use a fresh directory for each attempt. Record the date and time zone, app
build or source revision, environment, action and observed result. Keep failed
attempts alongside later retries and link them in a short summary. For an
incident, distinguish capture initiation, transfer, archive validation and
analysis. Save only a sanitized account of the findings in the repository.

| Location under `work/` | Contents and handling |
| --- | --- |
| `support/YYYY-MM-DD-topic/` | Original incident captures, failed transfers, manifests and derived analysis. Preserve original bytes and error records. |
| `checkpoints/` | Signed teaching fallback and metadata. Preserve until the maintainer retires it. A Git tag retains source only. |
| `device-builds/` | Historical device builds. Keep signing and source provenance. Verify installation separately. |
| `maintenance/YYYY-MM-DD/` | Private inventories, consistency reviews and cleanup results. Use a new subdirectory for each pass. |
| `history/` | Early screenshots and build logs. Preserve relocation manifests, compatibility links and original OS/build labels. |
| `DerivedData*`, build and probe outputs | Inventory these before cleanup. Rebuildable caches may sit beside irreplaceable evidence. |

## Inventory without modifying evidence

If `work/` already exists, run the following from the repository root. The
output directory must be new and ignored by Git. Use a different name for
a second run in the same second.

```sh
python3 scripts/catalog-local-artifacts.py --root work \
  --output "work/maintenance/$(date -u +%Y-%m-%d)/catalog-$(date -u +%H%M%S)"
```

The [catalog tool](../scripts/catalog-local-artifacts.py) writes a private
`README.md` and `inventory.json` with sizes, file counts, paths and any scan
errors. It skips maintenance directories and records symbolic links without
following them. This command covers this checkout's `work/` only. It leaves
`outputs/`, external caches and devices untouched.

The inventory uses file metadata. It can list partial transfers alongside
journal copies, exported reports and extracted log archives. Check original
operation manifests and archive validation results before drawing conclusions.
Review scan errors and confirm which products are reproducible before cleanup.
The tool never deletes inputs. Preserve signed checkpoints and incident
captures regardless of age.

## December 12, 2026 evidence preservation

The private maintenance review retained the compressed December 2, 3, 4 and
10 captures. Fourteen extracted archives were removed after matching the
files to the originals by path and SHA-256. An older note may still name
an extracted directory. Ask for the matching original and validation record.
Extract only the required members to a fresh private directory. Some duplicate
downloads were hard-linked, so keep originals read-only and edit independent
copies. Earlier incomplete transfers remain failed attempts even when another
copy was subsequently verified.

## November 5, 2026 cleanup

A metadata inventory preceded removal of 146 compiler-cache/intermediate
directories (32,634 generated files, about 2.10 GiB allocated). Only enumerated
`ModuleCache.noindex` and `Build/Intermediates.noindex` directories were removed.
Each path was checked for symlinks and excluded from active worktrees,
checkpoints and historical device-build trees. These files regenerate on build.

Signed products, archives, build logs, raw journals, sysdiagnoses, Apple feedback
attachments and manifests were retained. The private inventory, removal plan
and result were recorded under `work/maintenance/2026-11-05-review/` on the
machine used for that pass. The cleanup left devices and Git history unchanged.
