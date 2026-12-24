#!/usr/bin/env bash
# Apply the generator fixes from this Chipyard revision to initialized modules.
set -euo pipefail
repo=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
apply_generator_patch() {
    local parent=$1 module=$2 patch=$3 expected
    local checkout="$parent/$module"
    [[ -e "$checkout/.git" ]] || return 0
    expected=$(git -C "$parent" rev-parse "HEAD:$module")
    if [[ "$(git -C "$checkout" rev-parse HEAD)" != "$expected" ]]; then
        echo "$checkout differs from the pinned patch base $expected." >&2
        return 1
    fi
    if ! git -C "$checkout" apply --reverse --check "$repo/$patch" 2>/dev/null; then
        git -C "$checkout" apply "$repo/$patch"
        echo "Applied $patch"
    fi
}

for module in boom icenet radiance shuttle testchipip vexiiriscv; do
    apply_generator_patch "$repo" "generators/$module" "$module.patch"
done
apply_generator_patch "$repo/generators/radiance" src/main/resources/vsrc/vortex vortex.patch
