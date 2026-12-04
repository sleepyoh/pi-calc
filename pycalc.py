#!/usr/bin/env python3
"""Single-core CPU benchmark: compute pi with the Gauss-Legendre algorithm.

Run directly for a text result, or with --json for machine-readable output
(used by pycalc_gui.py).
"""
import argparse
import decimal
import json
import math
import platform
import time

DEFAULT_DIGITS = 100_000

# Known first 50 decimals of pi, used to sanity-check the result.
PI_PREFIX = "3.14159265358979323846264338327950288419716939937510"


def calculate_pi(digits):
    """Return pi as a string with `digits` decimal places, plus the iteration count.

    Gauss-Legendre converges quadratically (correct digits roughly double each
    iteration), so ~log2(digits) iterations are needed.
    """
    max_iterations = int(math.log2(max(digits, 2))) + 10

    with decimal.localcontext() as ctx:
        ctx.prec = digits + 10  # guard digits for intermediate rounding
        D = decimal.Decimal

        a = D(1)
        b = D(1) / D(2).sqrt()
        t = D(1) / D(4)
        p = D(1)
        threshold = D(1).scaleb(-(digits + 2))  # 1e-(digits+2)

        iterations = 0
        while True:
            iterations += 1
            a_next = (a + b) / 2
            a, b, t, p = a_next, (a * b).sqrt(), t - p * (a - a_next) ** 2, 2 * p

            if abs(a - b) < threshold:
                break
            if iterations >= max_iterations:
                raise RuntimeError(f"No convergence after {iterations} iterations")

        pi = (a + b) ** 2 / (4 * t)

    # "3." plus the requested number of decimals (truncated, not rounded).
    return str(pi)[:digits + 2], iterations


def cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def run_benchmark(digits=DEFAULT_DIGITS):
    """Time calculate_pi() and return the result with system info."""
    start = time.perf_counter()
    pi, iterations = calculate_pi(digits)
    seconds = time.perf_counter() - start

    check_len = min(len(PI_PREFIX), len(pi))
    return {
        "digits": digits,
        "seconds": seconds,
        "iterations": iterations,
        "pi_prefix": pi[:102],
        "verified": pi[:check_len] == PI_PREFIX[:check_len],
        "python_version": platform.python_version(),
        "cpu_model": cpu_model(),
        "hostname": platform.node(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--digits", type=int, default=DEFAULT_DIGITS,
                        help=f"decimal digits to compute (default {DEFAULT_DIGITS})")
    parser.add_argument("--json", action="store_true", help="print result as JSON")
    args = parser.parse_args()
    if args.digits < 1:
        parser.error("--digits must be at least 1")

    if args.json:
        print(json.dumps(run_benchmark(args.digits)))
        return

    print(f"Calculating Pi to {args.digits} digits using Gauss-Legendre algorithm...")
    r = run_benchmark(args.digits)
    print(f"Pi (first 100 digits): {r['pi_prefix']}")
    print(f"Calculation took {r['seconds']:.2f} seconds.")
    print(f"Verified: {'yes' if r['verified'] else 'NO - result is wrong!'}")
    print(f"CPU: {r['cpu_model']}  |  Python {r['python_version']}  |  {r['hostname']}")


if __name__ == "__main__":
    main()
