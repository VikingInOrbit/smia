"""The look of this project's programs: colours, rounded shapes and a few widgets.

    root = tk.Tk()
    look = apply(root)
    card = Card(root, "Material")
    card.row("Thickness", ttk.Spinbox(card), "mm", tip="Measure it with a caliper.")

smia writes this file, and only needs Python's own Tkinter for it. Change the look in the
style, not here, and then run smia update. Run the file by itself to see a sample.
"""

from __future__ import annotations

import base64
import math
import struct
import tkinter as tk
import zlib
from tkinter import font as tkfont
from tkinter import ttk

# --- Values from the style
PAGE = "#17181B"
CARD = "#23252B"
TEXT = "#F0F0F2"
MUTED = "#A9ACB5"
FIELD = "#121316"
BUTTON = "#3A3D46"
HOVER = "#4B4F5A"
LINE = "#454954"
MAIN = "#D92F2B"
MAIN_TEXT = "#FFFFFF"
MAIN_HOVER = "#EE4A45"
FOCUS = "#F0F0F2"
WARNING = "#FFBF5C"
GOOD = "#1D4433"
GOOD_TEXT = "#7FE3B0"
UNSURE = "#4A3A18"
UNSURE_TEXT = "#FFCB72"
NONE = "#3A3D46"
NONE_TEXT = "#D3D5DA"
FONT = "Segoe UI"
SIZE = 10
GAP = 8
PAD = 14
CORNER = 6
CARD_CORNER = 10
# --- End of the values from the style

STATUS = {"good": (GOOD, GOOD_TEXT), "unsure": (UNSURE, UNSURE_TEXT), "none": (NONE, NONE_TEXT)}
NAME_WIDTH, FIELD_WIDTH = 124, 160  # The columns of a card. Sizes are for a normal screen.


class Look:
    """What `apply` made: `px` turns a size into pixels on this screen."""

    def __init__(self, root):
        self.scale = max(1.0, root.tk.call("tk", "scaling") * 72 / 96)
        self.root = root
        self.images = []  # Tk forgets a picture that nobody holds

    def px(self, size: float) -> int:
        """Size in pixels. Text grows with the screen by itself, but other sizes don't."""
        return round(size * self.scale)

    def picture(self, size, colour_at, stretch=0) -> tk.PhotoImage:
        """Make a square picture. `colour_at(x, y)` gives (colour, how much of it, 0 to 1).

        The middle row and column are repeated `stretch` times. Tk fills a large box
        with copies of the middle, which takes seconds when it is small.
        """

        def pixel(x, y):
            colour, cover = colour_at(x + 0.5, y + 0.5)
            return bytes(int(colour[i : i + 2], 16) for i in (1, 3, 5)) + bytes(
                [round(255 * max(0.0, min(1.0, cover)))]
            )

        times = [1 + stretch * (i == size // 2) for i in range(size)]
        rows = b"".join(
            (b"\0" + b"".join(pixel(x, y) * times[x] for x in range(size))) * times[y]
            for y in range(size)
        )
        full = size + stretch

        def chunk(kind, data):
            return (
                struct.pack(">I", len(data))
                + kind
                + data
                + struct.pack(">I", zlib.crc32(kind + data))
            )

        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">2I5B", full, full, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b"")
        )
        self.images.append(
            tk.PhotoImage(master=self.root, data=base64.b64encode(png), format="png")
        )
        return self.images[-1]

    def rounded(self, fill, edge=None, radius=CORNER) -> tk.PhotoImage:
        """A rounded box that can be stretched."""
        r = self.px(radius)
        size, line = 2 * r + 2, max(1.0, self.scale)

        def colour_at(x, y):
            far = (
                math.hypot(max(r - x, 0, x - size + r), max(r - y, 0, y - size + r)) - r
            )  # below 0 is inside
            if not (x < r or x > size - r) or not (y < r or y > size - r):
                far = max(-x, x - size, -y, y - size)
            inner = max(0.0, min(1.0, 0.5 - far - line)) if edge else 1.0
            return _mix(edge or fill, fill, inner), 0.5 - far

        return self.picture(size, colour_at, 200)

    def drawn(self, size, lines, colour, width=1.5, back=None) -> tk.PhotoImage:
        """A small sign made of lines, on a grid from 0 to 1.

        `back` is (fill, edge) for a rounded box behind it.
        """
        n, half = self.px(size), self.px(width * 10) / 20
        r, line = self.px(4), max(1.0, self.scale)

        def colour_at(x, y):
            near = min((_distance(x, y, *(v * n for v in s)) for s in lines), default=n)
            ink = max(0.0, min(1.0, half - near + 0.5))
            if not back:
                return colour, ink
            dx, dy = abs(x - n / 2) - n / 2 + r, abs(y - n / 2) - n / 2 + r
            far = math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - r
            box = _mix(back[1], back[0], max(0.0, min(1.0, 0.5 - far - line)))
            return _mix(box, colour, ink), 0.5 - far

        return self.picture(n, colour_at)


def _mix(a, b, part):
    return "#" + "".join(
        f"{round(int(a[i : i + 2], 16) * (1 - part) + int(b[i : i + 2], 16) * part):02x}"
        for i in (1, 3, 5)
    )


def _distance(x, y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def sharp_screen():
    """Ask Windows for sharp text on high-resolution screens. Call it before the window is made."""
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass


def apply(root) -> Look:
    """Give every ttk widget in a window the shared look."""
    look = Look(root)
    root.look = look
    root.configure(bg=PAGE)
    # Fields and table headings only follow these.
    for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
        tkfont.nametofont(name, root).configure(family=FONT, size=SIZE)
    px, st = look.px, ttk.Style(root)
    st.theme_use("clam")
    body, bold = (FONT, SIZE), (FONT, SIZE, "bold")
    st.configure(
        ".",
        background=CARD,
        foreground=TEXT,
        fieldbackground=FIELD,
        bordercolor=LINE,
        lightcolor=CARD,
        darkcolor=CARD,
        troughcolor=PAGE,
        insertcolor=TEXT,
        insertwidth=px(1),
        selectbackground=MAIN,
        selectforeground=MAIN_TEXT,
        font=body,
    )
    st.map(".", foreground=[("disabled", MUTED)])
    st.configure("Page.TFrame", background=PAGE)
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure("Warn.TLabel", foreground=WARNING)
    st.configure("Head.TLabel", font=(FONT, SIZE + 1, "bold"))
    st.configure("Big.TLabel", font=(FONT, SIZE + 8, "bold"))
    _boxes(look, st, bold)
    _fields(look, st)
    st.configure(
        "Treeview",
        background=FIELD,
        fieldbackground=FIELD,
        foreground=TEXT,
        rowheight=px(28),
        borderwidth=0,
    )
    st.configure(
        "Treeview.Heading", background=CARD, foreground=MUTED, relief="flat", padding=(px(6), px(5))
    )
    st.map("Treeview.Heading", background=[("active", CARD)])
    st.map("Treeview", background=[("selected", HOVER)], foreground=[("selected", TEXT)])
    bar = {
        "background": BUTTON,
        "troughcolor": PAGE,
        "bordercolor": PAGE,
        "lightcolor": BUTTON,
        "darkcolor": BUTTON,
        "gripcount": 0,
        "arrowsize": px(10),
    }
    for way, side in (("Vertical", "ns"), ("Horizontal", "ew")):
        st.configure(f"{way}.TScrollbar", **bar)
        st.map(
            f"{way}.TScrollbar",
            background=[("disabled", PAGE), ("active", HOVER)],
            lightcolor=[("disabled", PAGE)],
            darkcolor=[("disabled", PAGE)],
        )
        st.layout(
            f"{way}.TScrollbar",
            [
                (
                    f"{way}.Scrollbar.trough",
                    {
                        "sticky": side,
                        "children": [(f"{way}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
                    },
                )
            ],
        )
    st.configure("TNotebook", background=PAGE, borderwidth=0, tabmargins=(0, 0, 0, px(6)))
    st.configure(
        "TNotebook.Tab", background=PAGE, foreground=MUTED, padding=(px(18), px(8)), borderwidth=0
    )
    st.map(
        "TNotebook.Tab",
        background=[("selected", BUTTON), ("active", CARD)],
        foreground=[("selected", TEXT)],
        padding=[],
        expand=[],
    )
    for key, value in (
        ("background", FIELD),
        ("foreground", TEXT),
        ("selectBackground", MAIN),
        ("selectForeground", MAIN_TEXT),
        ("font", (FONT, SIZE)),
    ):
        root.option_add("*TCombobox*Listbox." + key, value)
    return look


def _boxes(look, st, bold):
    """Buttons, cards and status pills: a rounded picture behind the text."""
    px = look.px

    def box(name, normal, states=(), radius=CORNER):
        st.element_create(
            name,
            "image",
            look.rounded(*normal, radius=radius),
            *((*s, look.rounded(*c, radius=radius)) for s, c in states),
            border=px(radius),
            padding=0,
            width=px(2 * radius),
            height=px(2 * radius),
            sticky="nswe",
        )

    def button(style, fill, hover, edge=None):
        edge = edge or fill
        box(
            f"{style}.box",
            (fill, edge),
            [
                (("disabled",), (CARD, LINE)),
                (("pressed",), (fill, TEXT)),
                (("active",), (hover, hover)),
                (("focus",), (fill, FOCUS)),
            ],
        )
        st.layout(
            style,
            [
                (
                    f"{style}.box",
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Button.padding",
                                {
                                    "sticky": "nswe",
                                    "children": [("Button.label", {"sticky": "nswe"})],
                                },
                            )
                        ],
                    },
                )
            ],
        )
        st.configure(
            style, padding=(px(12), px(7)), anchor="center", background=CARD, borderwidth=0
        )
        st.map(
            style, background=[("active", CARD), ("disabled", CARD)]
        )  # the theme has a light colour here, and it shows in the corners

    button("TButton", BUTTON, HOVER)
    button("Accent.TButton", MAIN, MAIN_HOVER)
    st.configure("Accent.TButton", font=bold, foreground=MAIN_TEXT)
    button("Small.TButton", CARD, HOVER, LINE)
    st.configure("Small.TButton", padding=(px(8), px(3)))
    # A row of these works as tabs: the chosen one is filled.
    box("Tab.box", (CARD, CARD), [(("selected",), (BUTTON, BUTTON)), (("active",), (LINE, LINE))])
    st.layout(
        "Tab.TRadiobutton",
        [
            (
                "Tab.box",
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "Radiobutton.padding",
                            {"sticky": "nswe", "children": [("Radiobutton.label", {"sticky": ""})]},
                        )
                    ],
                },
            )
        ],
    )
    st.configure("Tab.TRadiobutton", padding=(px(16), px(6)), anchor="center")
    st.map("Tab.TRadiobutton", foreground=[("!selected", MUTED)], background=[])
    box("Card.box", (CARD, CARD), radius=CARD_CORNER)
    st.layout("Card.TFrame", [("Card.box", {"sticky": "nswe"})])
    st.configure("Card.TFrame", background=PAGE)
    for key, (fill, text) in STATUS.items():
        box(f"{key}.pill", (fill, fill), radius=11)
        st.layout(
            f"{key}.TLabel",
            [
                (
                    f"{key}.pill",
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Label.padding",
                                {
                                    "sticky": "nswe",
                                    "children": [("Label.label", {"sticky": "nswe"})],
                                },
                            )
                        ],
                    },
                )
            ],
        )
        st.configure(
            f"{key}.TLabel", foreground=text, font=bold, padding=(px(12), px(3)), anchor="center"
        )


def _fields(look, st):
    """Fields with rounded corners, arrows and check marks."""
    px = look.px
    st.element_create(
        "Round.field",
        "image",
        look.rounded(FIELD, LINE),
        ("disabled", look.rounded(CARD, LINE)),
        ("focus", look.rounded(FIELD, FOCUS)),
        border=px(CORNER),
        padding=0,
        width=px(2 * CORNER),
        height=px(2 * CORNER),
        sticky="nswe",
    )
    signs = {
        "down": ((0.25, 0.38, 0.5, 0.63), (0.5, 0.63, 0.75, 0.38)),
        "up": ((0.25, 0.62, 0.5, 0.37), (0.5, 0.37, 0.75, 0.62)),
    }
    st.element_create(
        "Pick.downarrow",
        "image",
        look.drawn(18, signs["down"], MUTED),
        ("active", look.drawn(18, signs["down"], TEXT)),
        width=px(28),
        sticky="",
    )
    for way, sign in signs.items():
        st.element_create(
            f"Spin.{way}arrow",
            "image",
            look.drawn(12, sign, MUTED),
            ("active", look.drawn(12, sign, TEXT)),
            width=px(22),
            height=px(14),
            sticky="",
        )
    text = {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]}
    st.layout(
        "TEntry", [("Round.field", {"sticky": "nswe", "children": [("Entry.padding", text)]})]
    )
    st.layout(
        "TCombobox",
        [
            (
                "Round.field",
                {
                    "sticky": "nswe",
                    "children": [
                        ("Pick.downarrow", {"side": "right", "sticky": "ns"}),
                        (
                            "Combobox.padding",
                            {
                                "expand": "1",
                                "sticky": "nswe",
                                "children": [("Combobox.textarea", {"sticky": "nswe"})],
                            },
                        ),
                    ],
                },
            )
        ],
    )
    st.layout(
        "TSpinbox",
        [
            (
                "Round.field",
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "null",
                            {
                                "side": "right",
                                "sticky": "ns",
                                "children": [
                                    ("Spin.uparrow", {"side": "top", "sticky": "e"}),
                                    ("Spin.downarrow", {"side": "bottom", "sticky": "e"}),
                                ],
                            },
                        ),
                        (
                            "Spinbox.padding",
                            {
                                "sticky": "nswe",
                                "children": [("Spinbox.textarea", {"sticky": "nswe"})],
                            },
                        ),
                    ],
                },
            )
        ],
    )
    for style in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(style, padding=(px(10), px(6), px(6), px(6)), background=CARD)
        st.map(
            style,
            background=[],
            foreground=[("disabled", MUTED)],
            selectbackground=[("!focus", FIELD)],
            selectforeground=[("!focus", TEXT)],
        )
    tick = ((0.25, 0.52, 0.43, 0.7), (0.43, 0.7, 0.76, 0.32))
    st.element_create(
        "Tick.indicator",
        "image",
        look.drawn(18, (), TEXT, back=(FIELD, LINE)),
        ("selected", look.drawn(18, tick, MAIN_TEXT, 2, (MAIN, MAIN))),
        ("active", look.drawn(18, (), TEXT, back=(FIELD, TEXT))),
        width=px(27),
        sticky="w",
    )
    st.layout(
        "TCheckbutton",
        [
            (
                "Checkbutton.padding",
                {
                    "sticky": "nswe",
                    "children": [
                        ("Tick.indicator", {"side": "left", "sticky": ""}),
                        ("Checkbutton.label", {"side": "left", "sticky": "nswe"}),
                    ],
                },
            )
        ],
    )
    st.configure("TCheckbutton", padding=(0, px(4)))
    st.map("TCheckbutton", background=[("active", CARD)])


class Tip:
    """A short explanation that shows while the pointer rests on a widget.

    With `click` it shows after a click instead. `text` is the text, or a function that gives it. Nothing shows when it is empty.
    """

    shown = None  # the open tip, of all tips

    def __init__(self, widget, text, click=False):
        self.widget, self.text, self.window, self.wait = widget, text, None, None
        if click:
            widget.configure(command=self.toggle)
            widget.winfo_toplevel().bind("<Button-1>", self._elsewhere, add="+")
            widget.winfo_toplevel().bind("<Escape>", lambda e: self.hide(), add="+")
            widget.winfo_toplevel().bind(
                "<FocusOut>", lambda e: widget.after_idle(self._left), add="+"
            )
        else:
            widget.bind("<Enter>", self._soon, add="+")
            for event in ("<Leave>", "<ButtonPress>", "<KeyPress>"):
                widget.bind(event, lambda e: self.hide(), add="+")
        widget.bind("<Destroy>", lambda e: self.hide(), add="+")

    def words(self) -> str:
        """The text as it is now."""
        return self.text() if callable(self.text) else self.text

    def _soon(self, _event):
        self.hide()
        self.wait = self.widget.after(450, self.show)

    def _elsewhere(self, event):
        if event.widget is not self.widget:
            self.hide()

    def _left(self):
        """Close it when the user goes to another program, because it would lie on top of that."""
        if self.window and not self.widget.tk.call("focus"):
            self.hide()

    def toggle(self):
        """Open or close it."""
        self.hide() if self.window else self.show()

    def show(self):
        """Open it under the widget, inside the screen."""
        self.wait = None
        words = self.words()
        if not words or self.window:
            return
        if Tip.shown:
            Tip.shown.hide()
        look, w = self.widget.winfo_toplevel().look, self.widget
        self.window = tk.Toplevel(w, bg=LINE)
        self.window.wm_overrideredirect(True)
        tk.Label(
            self.window,
            text=words,
            bg=BUTTON,
            fg=TEXT,
            font=(FONT, SIZE),
            justify="left",
            wraplength=look.px(340),
            padx=look.px(12),
            pady=look.px(9),
        ).pack(padx=1, pady=1)
        self.window.update_idletasks()
        wide, high = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
        x = max(0, min(w.winfo_rootx(), w.winfo_screenwidth() - wide - 8))
        y = w.winfo_rooty() + w.winfo_height() + look.px(4)
        if y + high > w.winfo_screenheight():
            y = w.winfo_rooty() - high - look.px(4)
        self.window.wm_geometry(f"+{x}+{y}")
        Tip.shown = self

    def hide(self):
        """Close it."""
        if self.wait:
            self.widget.after_cancel(self.wait)
            self.wait = None
        if self.window:
            self.window.destroy()
            self.window = None
            Tip.shown = None


class Card(ttk.Frame):
    """A rounded box with a title.

    Names, fields and units have their own columns, in the same place in every card.
    """

    def __init__(self, parent, title="", tip=""):
        self.look = parent.winfo_toplevel().look
        px = self.look.px
        super().__init__(
            parent, style="Card.TFrame", padding=(px(PAD), px(PAD - 3), px(PAD), px(PAD))
        )
        self.columnconfigure(0, minsize=px(NAME_WIDTH))
        self.columnconfigure(1, weight=1, minsize=px(FIELD_WIDTH))
        self.columnconfigure(2, minsize=px(34))
        self.next = 0
        if title:
            head = ttk.Frame(self)
            ttk.Label(head, text=title, style="Head.TLabel").pack(side="left")
            if tip:
                help_button = ttk.Button(head, text="?", width=2, style="Small.TButton")
                help_button.pack(side="right")
                self.tip = Tip(help_button, tip, click=True)
            self.wide(head)

    def row(self, name, widget, unit="", tip=""):
        """Add a field with its name and unit. Returns the widgets, so a program can hide them."""
        px = self.look.px
        label = ttk.Label(self, text=name)
        label.grid(row=self.next, column=0, sticky="w", padx=(0, px(GAP)), pady=px(3))
        number = unit or isinstance(
            widget, ttk.Spinbox
        )  # numbers are equally wide, and lists and text go to the edge
        widget.grid(row=self.next, column=1, columnspan=1 if number else 2, sticky="ew", pady=px(3))
        made = [label, widget]
        if unit:
            made.append(ttk.Label(self, text=unit, style="Muted.TLabel"))
            made[-1].grid(row=self.next, column=2, sticky="w", padx=(px(6), 0))
        if tip:
            made[0].tip = Tip(label, tip)
            widget.tip = Tip(widget, tip)
        self.next += 1
        return made

    def wide(self, widget, top=0):
        """Add something over the whole width."""
        px = self.look.px
        widget.grid(row=self.next, column=0, columnspan=3, sticky="ew", pady=(px(3 + top), px(3)))
        self.next += 1
        return widget


class Buttons(ttk.Frame):
    """A row of equally wide buttons that fills its place.

    Each is (text, command) or (text, command, style).
    """

    def __init__(self, parent, *buttons):
        super().__init__(parent)
        self.gap = parent.winfo_toplevel().look.px(GAP)
        self.made = [
            ttk.Button(
                self, text=text, command=command, width=-4, style=style[0] if style else "TButton"
            )
            for text, command, *style in buttons
        ]
        self.show(*self.made)

    def show(self, *buttons):
        """Show only these, and share the width between them."""
        for i, b in enumerate(self.made):
            b.grid_remove()
            self.columnconfigure(i, weight=0, uniform="")
        n = len(buttons)
        for i, b in enumerate(buttons):  # the gaps are shared, so that the buttons come out equal
            b.grid(
                row=0, column=i, sticky="ew", padx=(self.gap * i // n, self.gap * (n - 1 - i) // n)
            )
            self.columnconfigure(i, weight=1, uniform="same")


class Scroll(ttk.Scrollbar):
    """A scrollbar that is only there when it is needed. Pack it before the list or table."""

    def __init__(self, parent, view):
        super().__init__(parent, command=view.yview)
        self.view = view
        view.configure(yscrollcommand=self.set)

    def set(self, first, last):
        """Show it when something is out of sight."""
        super().set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.pack_forget()
        elif not self.winfo_manager():
            self.pack(side="right", fill="y", before=self.view)


class Pill(ttk.Label):
    """A status in one or two words, on a colour for good, unsure or none."""

    def __init__(self, parent, status="none", words=""):
        super().__init__(parent)
        self.set(status, words)

    def set(self, status: str, words: str):
        """Change the status and its words. A colour alone does not say enough."""
        self.configure(text=words, style=f"{status}.TLabel")


def sample():
    """Show every part once."""
    sharp_screen()
    root = tk.Tk()
    root.title("Sample")
    look = apply(root)
    card = Card(
        root,
        "Material",
        tip="Explanations are behind a question mark, or show when the pointer rests on a name.",
    )
    card.pack(padx=look.px(16), pady=look.px(16), fill="both", expand=True)
    box = ttk.Combobox(card, values=("MDF", "Clear acrylic", "Goat leather, natural"))
    box.set("Goat leather, natural")
    card.row("Material", box)
    spin = ttk.Spinbox(card, from_=0, to=20, increment=0.1)
    spin.set("3.2")
    card.row("Thickness", spin, "mm", "Measure it with a caliper.")
    line = ttk.Frame(card)
    for status, words in (("good", "Tested"), ("unsure", "Predicted"), ("none", "No setting")):
        Pill(line, status, words).pack(side="left", padx=(0, look.px(GAP)))
    card.wide(line, 4)
    card.wide(ttk.Label(card, text="Only vegetable tanned leather.", style="Warn.TLabel"))
    on = tk.BooleanVar(value=True)
    root.on = on
    card.wide(ttk.Checkbutton(card, text="Faint numbers", variable=on))
    card.wide(Buttons(card, ("Test square", None), ("Did it work?", None)), 4)
    card.wide(Buttons(card, ("Export", None, "Accent.TButton")))
    return root


if __name__ == "__main__":
    sample().mainloop()
