import sys
from collections import Counter


def main() -> None:
    counts: Counter[str] = Counter()
    for line in sys.stdin:
        line = line.strip()
        if line.startswith("[") and "]" in line:
            level = line[1 : line.index("]")]
            counts[level] += 1
    for level in sorted(counts):
        print(f"{level}:{counts[level]}")


if __name__ == "__main__":
    main()
