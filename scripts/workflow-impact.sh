#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# Route Watch checks and CodeQL from the GitHub event that triggered them.
set -eu
classifier=${1:?Pass the path classifier}
full_check() {
    exec python3 "$classifier" --all --output "$GITHUB_OUTPUT"
}
commit() {
    [ -n "$1" ] || return 1
    git rev-parse --verify --quiet --end-of-options "$1^{commit}"
}

case "$EVENT_NAME" in
    pull_request)
        base_tip=$(commit "$PR_BASE") || full_check
        head=$(commit "$PR_HEAD") || full_check
        # In a criss-cross merge, different bases may imply different paths.
        base=$(git merge-base --all "$base_tip" "$head") || full_check
        case "$base" in ''|*[!0-9a-f]*) full_check ;; esac
        ;;
    push)
        base=$(commit "$PUSH_BEFORE") || full_check
        head=$(commit "$GITHUB_SHA") || full_check
        ;;
    *) full_check ;;
esac

if python3 "$classifier" --base "$base" --head "$head" --output "$GITHUB_OUTPUT"; then
    exit 0
else
    status=$?
    # A range-read error selects full verification here. TestFlight invokes
    # the classifier directly and cannot publish on this error.
    [ "$status" -eq 65 ] || exit "$status"
    full_check
fi
