#!/bin/bash
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 of nieuwer is nodig. Installeer het via https://www.python.org/downloads/"
  read -r -p "Druk op Enter om te sluiten…"
  exit 1
fi

exec python3 launcher.py "$@"
