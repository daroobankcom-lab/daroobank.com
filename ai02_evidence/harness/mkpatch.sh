#!/bin/bash
# mkpatch.sh <tree> <out.patch> <file...>   (paths relative to the tree root)
tree=$1; out=$2; shift 2
: > "$out"
for f in "$@"; do
  if [ -f "base/$f" ]; then old="base/$f"; else old=/dev/null; fi
  git diff --no-index -- "$old" "$tree/$f" \
    | sed -e "s|^diff --git a/$old b/$tree/$f|diff --git a/$f b/$f|" \
          -e "s|^--- a/$old|--- a/$f|" \
          -e "s|^+++ b/$tree/$f|+++ b/$f|" \
          -e "s|^--- /dev/null|--- /dev/null|" \
          -e "s|^+++ b/$tree/$f|+++ b/$f|" >> "$out"
done
