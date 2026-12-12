#!/usr/bin/python3
"""Windows of dolphin-convert. Cancel exits with 0 and prints nothing.

ui.py form TITLE SUBTITLE BUTTON [LABEL TYPE VALUE]...   prints the values joined with |
ui.py progress TITLE SUBTITLE BUTTON                     reads "PERCENT" and "# TEXT" lines until EOF

TYPE is CB (VALUE is items joined with !, ^ marks the selected one), CHK (TRUE or FALSE), TEXT,
TRIM (LENGTH!START LABEL!END LABEL, prints START|END) or SIZE (MEGABYTES!MB LABEL!GB LABEL, prints megabytes).
TYPE@FORMAT!FORMAT... greys the field out unless the first field is one of these.
"""
import os
import sys
import threading

import gi

gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango

CSS = """
window { --accent-bg-color: #087377; --accent-fg-color: #fff; }
progressbar trough, progressbar progress { min-height: 8px; border-radius: 4px; }
"""

mode, title, subtitle, action, *fields = sys.argv[1:]
GLib.set_prgname("dolphin-convert")  # Wayland finds the window icon by this name
if not Gtk.init_check():
    sys.exit("Cannot open the display")
Adw.init()
css = Gtk.CssProvider()
css.load_from_string(CSS)
Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

loop = GLib.MainLoop()
window = Adw.Window(title=title, default_width=420, resizable=False, icon_name="dolphin-convert")
window.connect("close-request", lambda *_: loop.quit())
escape = Gtk.ShortcutController()
escape.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("Escape"), Gtk.NamedAction.new("window.close")))
window.add_controller(escape)


def label(text, *classes):
    return Gtk.Label(label=text, css_classes=classes, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=1, hexpand=True)


body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_start=24, margin_end=24, margin_bottom=18)
head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
head.append(Gtk.Image(icon_name="dolphin-convert", pixel_size=56, margin_bottom=4))
head.append(label(title, "title-2"))
status = label(subtitle, "dim-label")
head.append(status)
body.append(head)
button = Gtk.Button(label=action, halign=Gtk.Align.CENTER, css_classes=["pill"])


def combo_row(name, value):
    items = value.split("!")
    selected = next((i for i, item in enumerate(items) if item.startswith("^")), 0)
    items[selected] = items[selected].removeprefix("^")
    row = Adw.ComboRow(title=name, model=Gtk.StringList.new(items), selected=selected)
    return row, lambda: items[row.get_selected()]


def switch_row(name, value):
    row = Adw.SwitchRow(title=name, active=value == "TRUE")
    return row, lambda: "TRUE" if row.get_active() else "FALSE"


def entry_row(name, value):
    row = Adw.EntryRow(title=name, text=value, activates_default=True)
    return row, lambda: row.get_text().strip()


def clock(value):
    s = int(value)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


class RangeBar(Gtk.DrawingArea):
    KNOB = 10

    def __init__(self, length, changed):
        super().__init__(content_height=2 * self.KNOB + 8, hexpand=True, cursor=Gdk.Cursor.new_from_name("pointer"))
        self.length, self.values, self.changed, self.held = length, [0.0, length], changed, 0
        self.gap = min(1.0, length / 2)  # so start and end never meet
        self.set_draw_func(self.draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.begin)
        drag.connect("drag-update", lambda g, dx, _: self.move(g.get_start_point()[1] + dx))
        self.add_controller(drag)

    def x_of(self, value):
        return self.KNOB + value / self.length * (self.get_width() - 2 * self.KNOB)

    def begin(self, _, x, __):
        start, end = (self.x_of(v) for v in self.values)
        self.held = 0 if abs(x - start) < abs(x - end) or (x < start and start == end) else 1
        self.move(x)

    def move(self, x):
        value = (x - self.KNOB) / max(1, self.get_width() - 2 * self.KNOB) * self.length
        low, high = (0, self.values[1] - self.gap) if self.held == 0 else (self.values[0] + self.gap, self.length)
        self.set(self.held, min(max(value, low), high))
        self.changed(self.held)

    def set(self, i, value):
        self.values[i] = min(max(value, 0), self.length)
        self.queue_draw()

    def draw(self, _, cr, width, height):
        y, fg = height / 2, self.get_color()
        start, end = (self.x_of(v) for v in self.values)
        cr.set_line_cap(1)  # round
        cr.set_line_width(4)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.15)
        cr.move_to(self.KNOB, y), cr.line_to(width - self.KNOB, y), cr.stroke()
        cr.set_source_rgb(0x08 / 255, 0x73 / 255, 0x77 / 255)  # accent from CSS
        cr.move_to(start, y), cr.line_to(end, y), cr.stroke()
        for x in start, end:
            cr.arc(x, y + 1, self.KNOB, 0, 6.3)
            cr.set_source_rgba(0, 0, 0, 0.25)
            cr.fill()
            cr.arc(x, y, self.KNOB, 0, 6.3)
            cr.set_source_rgb(1, 1, 1)
            cr.fill()


def trim_row(name, value):
    length, *names = value.split("!")
    length = float(length)
    width = 6 if length >= 3600 else 4  # digits of H:MM:SS or M:SS
    entries = [Gtk.Entry(text=clock(v), width_chars=8, max_width_chars=8, xalign=0.5, valign=Gtk.Align.CENTER,
                         activates_default=True, input_purpose=Gtk.InputPurpose.DIGITS, css_classes=["numeric"])
               for v in (0, length)]
    digits = ["", ""]  # typed digits fill the clock from the right, like a microwave
    fresh = [True, True]
    pending = [False, False]
    quiet = False

    def put(i, text):
        nonlocal quiet
        quiet = True
        entries[i].set_text(text)
        entries[i].set_position(-1)
        quiet = False

    def show_span():
        row.set_subtitle(clock(bar.values[1] - bar.values[0]))

    def slid(i):
        digits[i], fresh[i] = "", True
        put(i, clock(bar.values[i]))
        show_span()

    def typed(i):
        d = digits[i].rjust(3, "0")
        sec, mins, hours = d[-2:], d[-4:-2], d[:-4]
        put(i, f"{int(hours)}:{mins.rjust(2, '0')}:{sec}" if hours else f"{int(mins)}:{sec}")
        value = int(hours or 0) * 3600 + int(mins) * 60 + int(sec)
        bar.set(i, min(value, bar.values[1] - bar.gap) if i == 0 else max(value, bar.values[0] + bar.gap))
        show_span()

    def key(_, keyval, __, state, i):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            return False  # let Ctrl+C/V/A through
        char = chr(Gdk.keyval_to_unicode(keyval))
        if keyval in (Gdk.KEY_BackSpace, Gdk.KEY_Delete):
            digits[i], fresh[i] = ("" if fresh[i] else digits[i][:-1]), False
        elif char.isdigit():
            if fresh[i]:
                digits[i], fresh[i] = "", False
            if len(digits[i]) < width:
                digits[i] = (digits[i] + char).lstrip("0")
        else:
            return char.isprintable()
        typed(i)
        return True

    def pasted(i):
        if not quiet and not pending[i]:
            pending[i] = True
            GLib.idle_add(clean, i)  # can't set_text from inside "changed"

    def clean(i):
        pending[i] = False
        digits[i] = "".join(c for c in entries[i].get_text() if c.isdigit()).lstrip("0")[-width:]
        fresh[i] = False
        typed(i)

    def begin(i):
        fresh[i] = True

    row = Adw.ExpanderRow(title=name, show_enable_switch=True, enable_expansion=False)
    bar = RangeBar(length, slid)
    for i, (entry, label_text) in enumerate(zip(entries, names)):
        entry.update_property([Gtk.AccessibleProperty.LABEL], [label_text])
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", key, i)
        entry.add_controller(keys)
        entry.connect("changed", lambda _, i=i: pasted(i))
        focus = Gtk.EventControllerFocus()
        focus.connect("enter", lambda _, i=i: begin(i))
        focus.connect("leave", lambda _, i=i: slid(i))  # snap the text to where the knob stopped
        entry.add_controller(focus)
    show_span()
    box = Gtk.Box(spacing=10, margin_top=10, margin_bottom=10, margin_start=12, margin_end=12)
    box.append(entries[0]), box.append(bar), box.append(entries[1])
    row.add_row(Adw.PreferencesRow(activatable=False, child=box))

    def read():
        if not row.get_enable_expansion():
            return "|"
        start, end = (clock(v) for v in bar.values)
        if bar.values[0] <= 0:
            start = ""
        if bar.values[1] >= int(length):  # 4.02 s shows as 0:04, still the end
            end = ""
        return f"{start}|{end}"

    return row, read


def size_row(name, value):
    text, *units = value.split("!")
    row = Adw.EntryRow(title=name, text=text, activates_default=True, input_purpose=Gtk.InputPurpose.NUMBER)
    unit = Gtk.DropDown(model=Gtk.StringList.new(units), valign=Gtk.Align.CENTER, css_classes=["flat"])
    unit.update_property([Gtk.AccessibleProperty.LABEL], [name])
    row.add_suffix(unit)

    def changed(*_):  # digits and one separator only
        text, kept, separator = row.get_text(), "", False
        for c in text:
            if c.isdigit() or (c in ",." and not separator):
                kept, separator = kept + c, separator or c in ",."
        if kept[:7] != text:
            GLib.idle_add(fix, kept[:7])

    def fix(text):
        row.set_text(text)
        row.set_position(-1)

    row.connect("changed", changed)

    def read():
        try:
            number = float(row.get_text().strip().replace(",", ".") or 0)
        except ValueError:  # just "."
            number = 0
        megabytes = min(round(number * (1000 if unit.get_selected() == 1 else 1)), 999999)  # dolphin-convert takes up to 6 digits
        return str(megabytes) if megabytes > 0 else ""

    return row, read


def form():
    make = {"CB": combo_row, "CHK": switch_row, "TEXT": entry_row, "TRIM": trim_row, "SIZE": size_row}
    card = {"TRIM": "TEXT", "SIZE": "TEXT"}
    values, group, last, limited = [], None, None, []
    for name, kind, value in zip(*[iter(fields)] * 3):
        kind, _, only = kind.partition("@")
        if card.get(kind, kind) != last:  # every kind of control gets its own card
            group, last = Adw.PreferencesGroup(), card.get(kind, kind)
            body.append(group)
        row, read = make[kind](name, value)
        row.set_use_markup(False)
        group.add(row)
        if only:
            limited.append((row, only.split("!")))
            if kind in ("TEXT", "SIZE"):
                read = lambda row=row, read=read: read() if row.get_sensitive() else ""
        if not values:
            format_row = row
        values.append(read)

    def follow_format(*_):
        for row, formats in limited:
            row.set_sensitive(values[0]() in formats)

    if limited:
        format_row.connect("notify::selected", follow_format)
        follow_format()

    def accept(_):
        print("".join(read() + "|" for read in values), flush=True)
        loop.quit()

    button.add_css_class("suggested-action")
    button.connect("clicked", accept)
    window.set_default_widget(button)


def progress():
    bar = Gtk.ProgressBar()
    body.append(bar)
    button.connect("clicked", lambda _: loop.quit())

    def show(line):
        if line.startswith("# "):
            status.set_label(line[2:])
        elif line.isdigit():
            bar.set_fraction(min(int(line), 100) / 100)

    def read():
        for line in open(0, errors="replace"):
            GLib.idle_add(show, line.rstrip("\n"))
        GLib.idle_add(loop.quit)

    threading.Thread(target=read, daemon=True).start()


{"form": form, "progress": progress}[mode]()
body.append(button)
view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
    child=body, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=800))
# KDE puts the window icon in the title bar, next to the big logo
layout = Gtk.Settings.get_default().props.gtk_decoration_layout or ":close"
layout = ":".join(",".join(b for b in side.split(",") if b != "icon") for side in layout.split(":"))
view.add_top_bar(Adw.HeaderBar(show_title=False, decoration_layout=layout))
window.set_content(view)
window.present()
loop.run()
os._exit(0)  # the reading thread may still hold stdin
