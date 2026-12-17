#!/bin/bash
# Print the COBOL or JCL that was converted into a program or job.
# The copy saved at conversion time is used, so later edits to the source
# file are not shown.
#
#   ./original.sh HELLOWO2
#   ./original.sh FIZZBUZZ_jcl

if [ $# -ne 1 ]; then
  echo "Error: This script requires one command line parameter."
  exit 1
fi

cd "$(dirname "$0")"

name="$1"
name="${name%.py}"
name="${name#converted/}"

if [[ "$name" == *_jcl ]]; then
  stem="${name%_jcl}"
  sources=("converted/${stem}.jcl")
else
  stem="$name"
  sources=(
    "converted/${stem}.cbl"
    "converted/${stem}.cob"
    "converted/${stem}.cobol"
    "converted/${stem}.jcl"
  )
fi

for source in "${sources[@]}"; do
  if [ -f "$source" ]; then
    awk '{ printf "%6d  %s\n", NR, $0 }' "$source"
    exit 0
  fi
done

echo "No saved source for ${1} in converted/. Convert it with cobra.sh or boa.sh first." >&2
exit 1
