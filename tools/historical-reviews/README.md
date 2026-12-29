# Intermediate sources for the December 29 drafts

This archive supplements the two complete [source snapshots](https://github.com/qayshp/TeachingTimer/blob/main/docs/DIAGNOSTIC_TOOLING.md#recovering-history).
It retains the 67 earlier file versions that would otherwise depend on a live PR branch.
Each distinct file appears once under `versions/`, at its first use here.
The review branches remain authoritative for original commit history and discussion.
Neither draft is part of the shipping app. Never build a target from the version fragments.

## Restore a particular revision offline

Use a full clone of main and a POSIX shell. Pick a row below. The index file lists all differences
from that draft’s preserved tip, including file modes and removals. The two
tips themselves need no index. Use the ordinary experiment recovery tool for those.
To inspect the physical countdown source, run the following from the Git root.
This example uses a **new temporary index** and verifies the reconstructed tree
before exporting it. The current branch, working files and real index stay intact.
Use only a trusted archive. No Apple credentials or physical devices are required.

```sh
(
  set -eu
  umask 077
  mkdir -p work
  out=$(mktemp -d "$PWD/work/history.XXXXXX")
  export GIT_INDEX_FILE="$out/index"
  source=pr-58/c0f0b73a1b6b
  archive=${REVIEW_ARCHIVE:?Set REVIEW_ARCHIVE to the review archive commit listed in the main experiment guide}
  git show "${archive}:tools/historical-reviews/indexes/$source.txt" > "$out/changes"
  git read-tree 2c208dfabea44335164a9f6a1d77d4280eb4cd9c
  git update-index --index-info < "$out/changes"
  tree=$(git write-tree)
  test "$tree" = 013a69ac1d29dc843154dca30b20f82fe06f4020
  git archive --format=tar "$tree" > "$out/source.tar"
  echo "$out/source.tar"
)
```

For another entry change source, the read-tree commit and the expected tree together.
Use `2e38da3d411317557970bdb666c9f1ace7a96a08` for PR 33 or
`2c208dfabea44335164a9f6a1d77d4280eb4cd9c` for PR 58.
The [current comparison](https://github.com/qayshp/TeachingTimer/blob/main/tools/song-bridge/DIAL_COMPARISON.md)
qualifies the dial trial. The original commits may move out of a contributor’s clone.
These overlays reconstruct file trees only. They never recreate commit identities or reviews.

| Original revision and index | Expected Git tree | First-seen files | Purpose |
| --- | --- | ---: | --- |
| [`pr-33/bb0ae03f16c7`](indexes/pr-33/bb0ae03f16c7.txt) | `f982d43918b59221a913095d43b5441f0b62eb86` | 2 | Experiment with stable native volume hosting outside the clock timeline |
| [`pr-33/8feb35cb6004`](indexes/pr-33/8feb35cb6004.txt) | `56314a72e67ef6c9895ea536533d0f91ef83cf4d` | 4 | Document volume startup timeline and guard Simulator input from dialogs |
| [`pr-33/ddd48f0e3f03`](indexes/pr-33/ddd48f0e3f03.txt) | `db9a7e8b539a2859ef94b38d8f1109200f753a0b` | 4 | Compare successful volume initialization and consolidate diagnostic evidence |
| [`pr-33/6a61fdd72e5e`](indexes/pr-33/6a61fdd72e5e.txt) | `dc4984faab8af086078a2642b35c4111d6b7498a` | 1 | Record recalled upward Crown adjustment during volume silencing |
| [`pr-33/ef8888db9aad`](indexes/pr-33/ef8888db9aad.txt) | `65c14df7c3d1d6b6c046b4f42caeb8689ef8b304` | 6 | Add isolated Crown event calibrator and CI compile guard |
| [`pr-33/a3501e72eba8`](indexes/pr-33/a3501e72eba8.txt) | `91d068df25a89a750c9a57f3272a3acd7a6a5987` | 2 | Document Crown sign limits and native stale-state experiment |
| [`pr-33/03bb9ce98d29`](indexes/pr-33/03bb9ce98d29.txt) | `f50b83e44f1c43a625affecc0de61a4889a7b324` | 9 | Preserve media experiment tooling and prepare supervised device tests |
| [`pr-33/9972f66b170f`](indexes/pr-33/9972f66b170f.txt) | `b059a9e82831147cdcd48dcd2af261a62b03e037` | 1 | Specify stale volume-state physical test arms |
| [`pr-33/bbf367dbcfeb`](indexes/pr-33/bbf367dbcfeb.txt) | `2237edf2a1b722f1ad62160f24a7d64919b4ced9` | 7 | Prepare hypothesis-driven physical volume and media tests |
| [`pr-33/53705ab4ba55`](indexes/pr-33/53705ab4ba55.txt) | `231a9d4e94db279eb8b9dd3d0aeec211e2f326c8` | 0 | Use a shared monotonic clock for physical-test marks |
| [`pr-33/df589f5eb3a6`](indexes/pr-33/df589f5eb3a6.txt) | `7010bf3cc42f6f0c29aa934aac57df7ccb8e8122` | 5 | Harden Device Hub rehearsal and document capture limits |
| [`pr-33/8ab432005c92`](indexes/pr-33/8ab432005c92.txt) | `368df3c9e3a79ad875ed780f958e2509ac88d8a3` | 4 | Preserve physical volume comparison and Mirroring controls |
| [`pr-33/986b07392cc3`](indexes/pr-33/986b07392cc3.txt) | `d78e6369a0bc478a4545a33c408677be11710822` | 1 | Preserve source-handoff evidence and reviewed host focus guards |
| [`pr-33/aaa78fbea700`](indexes/pr-33/aaa78fbea700.txt) | `c63194dc84074b6fca4b84d0dfddb36a5305686c` | 1 | Document physical source handoff and automatic recovery qualification |
| [`pr-33/f5647f37d006`](indexes/pr-33/f5647f37d006.txt) | `676e0b2769e0a2321dad60d0cbba5fbf9d35215b` | 1 | Record paused physical media testing and playback compatibility observations |
| [`pr-33/7c9b0b053fc1`](indexes/pr-33/7c9b0b053fc1.txt) | `0eb1b98c9c57dec23b28c0ee228477100f602d92` | 2 | Investigate capture-related music silence using saved evidence and documentation |
| `pr-33/219d6367b7dd` (tip) | `34ee6054b1d4fcad2c1ac77a4aeaea59024b72df` | 0 | Identify Codex visualizer capture and prioritize an isolated interference test |
| [`pr-58/b34f54c219a3`](indexes/pr-58/b34f54c219a3.txt) | `23e68640660a99445480e85e8715f46403836ba2` | 2 | Share the verified song timing model and hand-aware layout with the dial |
| [`pr-58/f17c8c4edd69`](indexes/pr-58/f17c8c4edd69.txt) | `bc57982832dc795a9fe23b31e7187739d27845ed` | 10 | Prototype an opt-in iPhone Music countdown on the teaching dial |
| [`pr-58/9d05439d7b1f`](indexes/pr-58/9d05439d7b1f.txt) | `2e592a6b68665cdb60af8760248c8b2aadf24e58` | 2 | Keep the 15-second budget across connection changes |
| [`pr-58/c0f0b73a1b6b`](indexes/pr-58/c0f0b73a1b6b.txt) | `013a69ac1d29dc843154dca30b20f82fe06f4020` | 2 | Check companion opt-in, accessible setup and separate study identities |
| [`pr-58/5a879156b899`](indexes/pr-58/5a879156b899.txt) | `11656756a99194217c3bac65f820aa33fbb4d0a4` | 0 | Bring the preserved research, independent fixtures and measured Watch gaps into the prototype |
| [`pr-58/a72bbd7ec653`](indexes/pr-58/a72bbd7ec653.txt) | `8d624629094b7a2571576d8249a0d0686f381de9` | 1 | Check that only the iPhone requests Music access and flag outdated store copy |
| [`pr-58/098eb88f166a`](indexes/pr-58/098eb88f166a.txt) | `f863495f79464207dbf9fc6a7730e6fbffb0317f` | 0 | Stop the companion between UI cases before altering Simulator state |
| `pr-58/82a694df54bd` (tip) | `37f647d5d04c476cda9d4e6092f72d92c79c87fa` | 0 | Include the main-branch record of the December 29 comparison |
