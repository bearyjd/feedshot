#!/bin/sh
# Scans the lines a branch adds for text that must not be published: private network addresses
# and personal paths. Usage: tools/ci/pii_scan_diff.sh BASE   (BASE is a tag or commit; it scans
# `git diff BASE...HEAD` of the whole repository, whatever folder it is run from). Exits 1 and prints
# the hits when there is one, 0 when there is none, and with another status when it could not scan.
#
# Patterns that name this project's own private values (scanner serial numbers, e-mail addresses,
# host names) are not kept in this public repository. Put them, one extended regular expression
# per line, in a file outside the checkout and name it in FASTFOTO_PII_EXTRA_FILE. The release
# checklist (docs/release-process.md) requires that file to exist.
#
# This script is left out of its own scan, as is its test, because they contain the patterns.
set -eu

[ "$#" -eq 1 ] || { echo "usage: $0 BASE" >&2; exit 64; }
base=$1

extra_file=${FASTFOTO_PII_EXTRA_FILE:-}
case $extra_file in
  '' | /*) ;;
  *) extra_file=$(pwd)/$extra_file ;; # named from the caller's folder, which is left next
esac
top=$(git rev-parse --show-toplevel)
cd "$top"

patterns='192\.168\.|/var/home|/home/user'
if [ -n "$extra_file" ]; then
  [ -r "$extra_file" ] || { echo "cannot read FASTFOTO_PII_EXTRA_FILE" >&2; exit 66; }
  status=0
  # As bytes, here and below: in a UTF-8 locale grep leaves out the lines that are not valid UTF-8.
  extra=$(LC_ALL=C grep -v '^[[:space:]]*$' "$extra_file") || status=$?
  [ "$status" -le 1 ] || { echo "cannot search FASTFOTO_PII_EXTRA_FILE" >&2; exit "$status"; }
  # A file saved by a Windows editor: neither a byte order mark at its start nor the carriage return
  # of a CRLF line ending is part of a pattern. A line left blank would match everything: drop it.
  cr=$(printf '\r')
  bom=$(printf '\357\273\277')
  extra=$(printf '%s\n' "$extra" |
    LC_ALL=C sed -e "1s/^$bom//" -e "s/$cr\$//" -e '/^[[:space:]]*$/d' | paste -sd '|' -)
  [ -z "$extra" ] || patterns="$patterns|$extra"
fi

# On its own, not in a pipeline, so that a failing git (an unknown BASE) ends the script. A diff
# program from the user's git configuration would print something other than the added lines.
diff=$(git diff --no-ext-diff "$base"...HEAD -U0 --no-color -- . \
  ':(exclude)tools/ci/pii_scan_diff.sh' ':(exclude)tests/ci/test_pii_scan_diff.py')
# The file headers ("+++ b/name") stand before the first hunk of a file; inside a hunk every line
# with a "+" is an added one, also one whose own text starts with "++".
added=$(printf '%s\n' "$diff" |
  LC_ALL=C awk '/^diff /{hunk = 0} /^@@/{hunk = 1} hunk && /^[+]/')

# The status decides, not the output: 0 is a hit, 1 is none, anything else is no scan at all.
status=0
hits=$(printf '%s\n' "$added" | grep -n -E "$patterns") || status=$?
case $status in
  0)
    # grep does not print a hit that is not valid UTF-8: show it as bytes.
    [ -n "$hits" ] || hits=$(printf '%s\n' "$added" | LC_ALL=C grep -n -E "$patterns" || true)
    echo "PII scan: added lines match a forbidden pattern:" >&2
    printf '%s\n' "$hits" >&2
    exit 1
    ;;
  1) ;;
  *)
    echo "PII scan: the search failed; check the patterns in FASTFOTO_PII_EXTRA_FILE" >&2
    exit "$status"
    ;;
esac
echo "PII scan: no hits in $(printf '%s\n' "$added" | LC_ALL=C grep -c .) added lines"
