# Set Cover Blitz: Minimum Subsets in Least CPU

Entry for the make.fun bounty: https://make.fun/bounty/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499

## What it does
`main.py` finds the minimum number of subsets needed to cover a universe (exact set cover), or `-1` when covering is impossible, one answer per instance. It is an exact branch-and-bound solver with lower-bound pruning, optimized for least CPU time.

## Usage
On make.fun graders it reads `/input/<id>.in` and writes `/output/<id>.out`. For a local check, place an input file in `/input/` and run:

```bash
python3 main.py
```

Verified against the bounty sample and 607 random instances compared with brute-force enumeration.

## License
MIT (see LICENSE).
