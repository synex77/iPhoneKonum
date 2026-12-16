#!/bin/sh
# Linux: Qt penceresiyle acilir
cd "$(dirname "$0")" && PYWEBVIEW_GUI=qt exec .venv/bin/python app.py
