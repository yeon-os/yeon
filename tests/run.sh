#!/bin/sh
# Run all unit tests. Changes nothing on the computer.
cd "$(dirname "$0")" && exec python3 -B -m unittest discover -p 'test_*.py' "$@"
