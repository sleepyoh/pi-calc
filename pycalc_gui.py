#!/usr/bin/env python3
"""GTK4 front-end for pycalc.py.

Each run is a separate pycalc.py process, so the GUI can't affect the timing.
"""
import json
import os
import platform
import statistics
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pycalc import DEFAULT_DIGITS, cpu_model  # noqa: E402

PRESETS = [10_000, 50_000, 100_000, 250_000, 500_000, 1_000_000]


def fmt_digits(n):
    return f"{n // 1_000_000}M" if n >= 1_000_000 else f"{n // 1000}k"


class BenchWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Pi Benchmark")
        self.set_default_size(560, 520)

        self.host = platform.node()
        self.cpu = cpu_model()
        self.python = platform.python_version()
        self.results = []  # list of result dicts from pycalc --json
        self.proc = None
        self.cancellable = None

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(14)
        self.set_child(box)

        info = Gtk.Label(xalign=0, selectable=True)
        info.set_markup(
            f"<b>{GLib.markup_escape_text(self.cpu)}</b>\n"
            f"Host: {GLib.markup_escape_text(self.host)}   ·   Python {self.python}"
        )
        box.append(info)

        # Controls
        controls = Gtk.Box(spacing=8)
        box.append(controls)
        controls.append(Gtk.Label(label="Digits:"))
        self.dropdown = Gtk.DropDown.new_from_strings([fmt_digits(n) for n in PRESETS])
        self.dropdown.set_selected(PRESETS.index(DEFAULT_DIGITS))
        self.dropdown.connect("notify::selected", lambda *_: self.update_stats())
        controls.append(self.dropdown)

        self.run_btn = Gtk.Button(label="Run")
        self.run_btn.add_css_class("suggested-action")
        self.run_btn.connect("clicked", self.on_run)
        controls.append(self.run_btn)

        self.cancel_btn = Gtk.Button(label="Cancel", sensitive=False)
        self.cancel_btn.connect("clicked", self.on_cancel)
        controls.append(self.cancel_btn)

        self.spinner = Gtk.Spinner()
        controls.append(self.spinner)
        self.status = Gtk.Label(label="Ready", xalign=0, hexpand=True)
        controls.append(self.status)

        # Stats for the selected digit count
        self.stats = Gtk.Label(xalign=0, selectable=True)
        box.append(self.stats)

        # Run history
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroller = Gtk.ScrolledWindow(vexpand=True, child=self.listbox)
        scroller.add_css_class("frame")
        box.append(scroller)

        # Pi digits of the latest run
        self.pi_label = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.pi_label.add_css_class("monospace")
        self.pi_label.set_wrap_mode(Pango.WrapMode.CHAR)
        box.append(self.pi_label)

        copy_btn = Gtk.Button(label="Copy summary", halign=Gtk.Align.END)
        copy_btn.connect("clicked", self.on_copy)
        box.append(copy_btn)

        self.update_stats()

    def selected_digits(self):
        return PRESETS[self.dropdown.get_selected()]

    def set_running(self, running, text):
        self.run_btn.set_sensitive(not running)
        self.dropdown.set_sensitive(not running)
        self.cancel_btn.set_sensitive(running)
        self.spinner.set_spinning(running)
        self.status.set_text(text)

    def on_run(self, _btn):
        digits = self.selected_digits()
        self.set_running(True, f"Running {fmt_digits(digits)} digits…")
        self.cancellable = Gio.Cancellable()
        self.proc = Gio.Subprocess.new(
            [sys.executable, os.path.join(HERE, "pycalc.py"), "--json", "--digits", str(digits)],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE,
        )
        self.proc.communicate_utf8_async(None, self.cancellable, self.on_finished)

    def on_cancel(self, _btn):
        if self.proc:
            self.proc.force_exit()
        if self.cancellable:
            self.cancellable.cancel()

    def on_finished(self, proc, res):
        self.proc = self.cancellable = None
        try:
            _ok, out, err = proc.communicate_utf8_finish(res)
        except GLib.Error:
            self.set_running(False, "Cancelled")
            return
        if not proc.get_successful():
            self.set_running(False, "Cancelled" if proc.get_if_signaled() else "Failed")
            if err:
                self.pi_label.set_text(err.strip().splitlines()[-1])
            return

        r = json.loads(out)
        self.results.append(r)
        mark = "✓" if r["verified"] else "✗ WRONG RESULT"
        row = Gtk.Label(
            xalign=0,
            label=f"#{len(self.results)}   {fmt_digits(r['digits']):>5}   "
                  f"{r['seconds']:.2f} s   {r['iterations']} iter   {mark}",
        )
        row.add_css_class("monospace")
        row.set_margin_top(4)
        row.set_margin_bottom(4)
        row.set_margin_start(8)
        self.listbox.append(row)
        self.pi_label.set_text(r["pi_prefix"][:62] + "…")
        self.set_running(False, f"Done in {r['seconds']:.2f} s")
        self.update_stats()

    def times_for(self, digits):
        return [r["seconds"] for r in self.results if r["digits"] == digits]

    def update_stats(self):
        digits = self.selected_digits()
        times = self.times_for(digits)
        if not times:
            self.stats.set_markup(f"<b>{fmt_digits(digits)}</b>: no runs yet")
            return
        text = f"<b>{fmt_digits(digits)}</b>: best {min(times):.2f} s"
        if len(times) > 1:
            text += f"   ·   median {statistics.median(times):.2f} s"
        text += f"   ·   {len(times)} run{'s' if len(times) > 1 else ''}"
        self.stats.set_markup(text)

    def on_copy(self, _btn):
        digits = self.selected_digits()
        times = self.times_for(digits)
        best = f"{min(times):.2f}" if times else "-"
        summary = f"{self.host} | {self.cpu} | Python {self.python} | {digits} digits | {best} s"
        self.get_clipboard().set(summary)
        self.status.set_text("Copied to clipboard")


def main():
    app = Gtk.Application(application_id="io.github.sleepyoh.PiCalc")
    app.connect("activate", lambda a: BenchWindow(a).present())
    app.run(None)


if __name__ == "__main__":
    main()
