#!/usr/bin/env python3
"""
Test harness for the Natar recommendation algorithm.
Run: uv run --with pulp python test_algorithm.py

CAPACITY MODEL:
- Main natar's capacity = TOTAL capacity for the cluster (main + all sub-natars)
- Sub-natar's capacity = physical limit of that sub-location within main's total
- Sub-natar allocations count against BOTH sub AND main's tracked capacity
- Example: Main(100) + Sub(50) = 100 total capacity, sub can hold up to 50 of those

INPUT FORMATS:
- Sites: [id, lat, long, casualties]
- Natars: [id, lat, long, capacity, is_main (1/0), father_id, wasRecommended, wasOpened]
"""
import os
from recommended_natars_algorithm.Algorithm.Algorithm import run_algorithm


def suppress_stdout():
    devnull = os.open(os.devnull, os.O_WRONLY)
    old_stdout = os.dup(1)
    os.dup2(devnull, 1)
    return devnull, old_stdout


def restore_stdout(devnull, old_stdout):
    os.dup2(old_stdout, 1)
    os.close(devnull)
    os.close(old_stdout)


def test(name, sites, natars, expected_total=None, expected_unalloc=None):
    devnull, old_stdout = suppress_stdout()
    rec, unalloc = run_algorithm(sites, natars)
    restore_stdout(devnull, old_stdout)

    total = sum(c for allocs in rec.values() for _, c in allocs)
    print(f'=== {name} ===')
    print(f'  Allocated: {total}', end='')
    if expected_total is not None:
        print(f' (expected {expected_total})', end='')
    print()
    for natar_id, allocs in sorted(rec.items()):
        print(f'    Natar {natar_id}: {sum(c for _, c in allocs)} from {[s for s, _ in allocs]}')
    print(f'  Unallocated: {unalloc if unalloc else "none"}')

    passed = True
    if expected_total is not None and total != expected_total:
        print(f'  FAIL: expected total {expected_total}')
        passed = False
    if expected_unalloc is not None and unalloc != expected_unalloc:
        print(f'  FAIL: expected unalloc {expected_unalloc}')
        passed = False
    if passed:
        print('  PASS')
    print()
    return passed


if __name__ == "__main__":
    results = []

    # === Basic allocation tests ===
    results.append(test(
        'Single site, single natar, plenty of capacity',
        sites=[[1, 32.08, 34.78, 100]],  # 80 after 0.8
        natars=[[10, 32.09, 34.78, 200, 1, 0, False, False]],
        expected_total=80, expected_unalloc=[]))

    results.append(test(
        'Site splits across 2 independent main natars',
        sites=[[1, 32.08, 34.78, 200]],  # 160 after 0.8
        natars=[
            [10, 32.09, 34.78, 100, 1, 0, False, False],
            [20, 32.07, 34.77, 100, 1, 0, False, False]
        ],
        expected_total=160, expected_unalloc=[]))

    results.append(test(
        'Insufficient total capacity',
        sites=[[1, 32.08, 34.78, 500]],  # 400 after 0.8
        natars=[[10, 32.09, 34.78, 100, 1, 0, False, False]],
        expected_total=100, expected_unalloc=[1]))

    results.append(test(
        'Multiple sites, enough capacity for all',
        sites=[
            [1, 32.085, 34.78, 100],  # 80
            [2, 32.080, 34.78, 100],  # 80
            [3, 32.075, 34.78, 100]   # 80 = 240 total
        ],
        natars=[
            [10, 32.09, 34.78, 100, 1, 0, False, False],
            [20, 32.08, 34.77, 100, 1, 0, False, False],
            [30, 32.07, 34.77, 100, 1, 0, False, False]
        ],
        expected_total=240, expected_unalloc=[]))

    results.append(test(
        'Zero casualties',
        sites=[[1, 32.08, 34.78, 0]],
        natars=[[10, 32.09, 34.78, 100, 1, 0, False, False]],
        expected_total=0, expected_unalloc=[]))

    results.append(test(
        'Large site across 4 natars',
        sites=[[1, 32.08, 34.78, 1000]],  # 800 after 0.8
        natars=[
            [10, 32.090, 34.78, 200, 1, 0, False, False],
            [20, 32.085, 34.78, 200, 1, 0, False, False],
            [30, 32.080, 34.78, 200, 1, 0, False, False],
            [40, 32.075, 34.78, 200, 1, 0, False, False]
        ],
        expected_total=800, expected_unalloc=[]))

    results.append(test(
        'Sites compete for limited capacity',
        sites=[
            [1, 32.085, 34.78, 250],  # 200 after 0.8
            [2, 32.080, 34.78, 250]   # 200 after 0.8 = 400 total
        ],
        natars=[[10, 32.09, 34.78, 300, 1, 0, False, False]],
        expected_total=300, expected_unalloc=[2]))

    # === Main/Sub natar capacity model tests ===
    results.append(test(
        'Main+Sub: sub capacity is PART OF main total (Main=100, Sub=50)',
        sites=[[1, 32.08, 34.78, 100]],  # 80 after 0.8
        natars=[
            [10, 32.09, 34.78, 100, 1, 0, False, False],   # Main: 100 total
            [11, 32.085, 34.785, 50, 0, 10, False, False]  # Sub: 50 of those 100
        ],
        expected_total=80, expected_unalloc=[]))

    results.append(test(
        'Main+Sub: main capacity limits total even if sub is larger',
        sites=[[1, 32.08, 34.78, 150]],  # 120 after 0.8
        natars=[
            [10, 32.09, 34.78, 100, 1, 0, False, False],    # Main: 100 total
            [11, 32.085, 34.785, 100, 0, 10, False, False]  # Sub: 100 cap but main limits
        ],
        expected_total=100, expected_unalloc=[1]))

    results.append(test(
        'Main+Sub: large main with small sub',
        sites=[[1, 32.08, 34.78, 200]],  # 160 after 0.8
        natars=[
            [10, 32.09, 34.78, 200, 1, 0, False, False],   # Main: 200 total
            [11, 32.085, 34.785, 50, 0, 10, False, False]  # Sub: 50 of those 200
        ],
        expected_total=160, expected_unalloc=[]))

    results.append(test(
        'Main+2Subs: all within main capacity',
        sites=[[1, 32.08, 34.78, 200]],  # 160 after 0.8
        natars=[
            [10, 32.09, 34.78, 200, 1, 0, False, False],    # Main: 200 total
            [11, 32.088, 34.785, 80, 0, 10, False, False],  # Sub1: 80
            [12, 32.086, 34.785, 80, 0, 10, False, False]   # Sub2: 80
        ],
        expected_total=160, expected_unalloc=[]))

    # === The original 620 bug case ===
    results.append(test(
        'Original 620 bug case (splits across all available natars)',
        sites=[
            [1, 32.0853, 34.7818, 620],  # 496
            [2, 32.0800, 34.7800, 60],   # 48
            [3, 32.0750, 34.7750, 45]    # 36 = 580 total
        ],
        natars=[
            [10, 32.0900, 34.7800, 150, 1, 0, False, False],
            [11, 32.0880, 34.7900, 80, 0, 10, False, False],
            [20, 32.0700, 34.7700, 100, 1, 0, False, False]
        ],
        expected_total=330, expected_unalloc=[1, 2, 3]))  # Total cap=330 < 580 needed

    results.append(test(
        'Exact capacity match',
        sites=[[1, 32.08, 34.78, 100]],  # 80 after 0.8
        natars=[[10, 32.09, 34.78, 80, 1, 0, False, False]],
        expected_total=80, expected_unalloc=[]))

    # Summary
    passed = sum(results)
    total = len(results)
    print(f'=== SUMMARY: {passed}/{total} tests passed ===')
