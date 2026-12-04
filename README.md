# pi-calc

Single-core CPU benchmark: computes pi with the Gauss-Legendre algorithm
(Python `decimal`) and reports how long it took. No dependencies beyond what
Fedora Silverblue/Kinoite ship (Python 3 + PyGObject/GTK4).

## GUI

```sh
python3 pycalc_gui.py
```

Pick a digit count (10k – 1M), press **Run**. Every run is listed. The window
shows best and median times for the selected digit count. **Copy summary** puts
`host | cpu | python | digits | best time` on the clipboard.

## Command line

```sh
python3 pycalc.py                    # 100,000 digits (default)
python3 pycalc.py --digits 500000
python3 pycalc.py --json             # machine-readable output
```

## Comparing machines

- Only compare results with the **same digit count and Python version**.
  `decimal` performance changes between Python releases.
- Run a few times and use the best or median. Close other heavy programs first.
