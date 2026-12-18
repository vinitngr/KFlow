#!/usr/bin/env python3
"""Run course search and course-detail checks only."""

from __future__ import annotations

import sys

from run_live_tests import main


if __name__ == "__main__":
    sys.exit(main(["--domain", "courses", *sys.argv[1:]]))
