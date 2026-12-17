#!/usr/bin/env python3
"""Add two command-line numbers."""

import sys


def main() -> int:
    if len(sys.argv) != 3:
        print("Erreur: Deux arguments sont necessaires.")
        return 1

    try:
        arg1 = float(sys.argv[1])
        arg2 = float(sys.argv[2])
    except ValueError:
        print("Erreur:Les arguments doiventetre des nombres.")
        return 1

    print(arg1 + arg2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
