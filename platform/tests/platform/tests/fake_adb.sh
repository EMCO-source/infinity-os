#!/bin/sh
# Fake adb. Device state files in $FAKE_DIR: <endpoint-with-colon-replaced>.down means offline.
FAKE_DIR=${FAKE_DIR:-/tmp/fakeadb}
if [ "$1" = "connect" ]; then echo "connected to $2"; exit 0; fi
if [ "$1" = "-s" ]; then
  ep=$(echo "$2" | tr ':' '_'); shift 2
  [ -f "$FAKE_DIR/$ep.down" ] && { echo "error: device offline" >&2; exit 1; }
  case "$1 $2" in
    "shell echo") echo ok;;
    "shell pm list"*) printf 'package:com.example.a\npackage:com.keep.b\n';;
    "shell input") ;;
    *) ;;
  esac
  echo "$@" >> "$FAKE_DIR/$ep.log"
  exit 0
fi
