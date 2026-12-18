#!/usr/bin/env python3
"""Run the ping and ping-authentication checks only."""

from __future__ import annotations

import sys

from run_live_tests import main


if __name__ == "__main__":
    sys.exit(main(["--domain", "ping", *sys.argv[1:]]))
