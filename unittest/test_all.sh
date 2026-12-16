#!/bin/bash
# Convert and run every COBOL program and every JCL job.
# The run uses a temporary copy of the workspace, so converted/ is not deleted.
cd "$(dirname "$0")/.."
exec python3 unittest/run_all.py
