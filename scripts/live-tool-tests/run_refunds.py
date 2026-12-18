#!/usr/bin/env python3
"""Run refund status and refund-request checks only."""

from __future__ import annotations

import sys

from run_live_tests import main


if __name__ == "__main__":
    sys.exit(main(["--domain", "refunds", *sys.argv[1:]]))
