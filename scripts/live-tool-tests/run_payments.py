#!/usr/bin/env python3
"""Run payment status and payment-write checks only."""

from __future__ import annotations

import sys

from run_live_tests import main


if __name__ == "__main__":
    sys.exit(main(["--domain", "payments", *sys.argv[1:]]))
