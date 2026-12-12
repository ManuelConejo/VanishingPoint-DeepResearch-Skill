#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Print the current UTC timestamp for run records."""
import argparse
import datetime


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))


if __name__ == '__main__':
    main()
