#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compatibility entrypoint: delegate package validation to V5 self-test."""
import runpy
from pathlib import Path
import sys
script=Path(__file__).with_name("v5_selftest.py")
if not script.is_file():
    raise SystemExit("V5 self-test missing")
sys.argv=[str(script), *sys.argv[1:]]
runpy.run_path(str(script),run_name="__main__")
