"""Work out how the programs of a style look, from its style.toml.

A style can say everything itself, in [app] and [app.colors]. What it leaves out is
worked out from its other colours, so every style also works for programs.
"""

import json
import re

START = "# --- Values from the style"
END = "# --- End of the values from the style"
SIZES = {
    "size": 10,  # of the text, in points
    "gap": 8,  # between cards and between buttons
    "padding": 14,  # inside a card
    "corner": 6,  # of buttons and fields
    "card_corner": 10,
}
# Warnings and the status of something, as background and text. No style names them yet.
STATUS = {
    "dark": {
        "warning": "FFBF5C",
        "good": "1D4433",
        "good_text": "7FE3B0",
        "unsure": "4A3A18",
        "unsure_text": "FFCB72",
    },
    "light": {
        "warning": "8A4B00",
        "good": "D5F0E1",
        "good_text": "14532D",
        "unsure": "FFE9BF",
        "unsure_text": "6B4300",
    },
}
# Text, what is behind it, and what people call the two.
READABLE = (
    ("text", "page"),
    ("text", "card"),
    ("text", "field"),
    ("text", "button"),
    ("muted", "card"),
    ("warning", "card"),
    ("main_text", "main"),
    ("good_text", "good"),
    ("unsure_text", "unsure"),
    ("none_text", "none"),
)
ENOUGH_CONTRAST = 4.5  # What WCAG 2.2, level AA, asks for normal text.


class StyleError(Exception):
    """The style has a mistake in [app]."""


def mixed(first: str, second: str, part: float) -> str:
    """Return a colour between two others. 0 is the first, and 1 is the second."""
    pairs = ((int(first[i : i + 2], 16), int(second[i : i + 2], 16)) for i in (0, 2, 4))
    return "".join(f"{round(one * (1 - part) + two * part):02X}" for one, two in pairs)


def contrast(first: str, second: str) -> float:
    """Return how well one colour is seen on another, from 1 to 21, as WCAG defines it."""

    def brightness(colour: str) -> float:
        parts = [int(colour[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        red, green, blue = (
            part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts
        )
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    dark, light = sorted((brightness(first), brightness(second)))
    return (light + 0.05) / (dark + 0.05)


def app_values(style: dict) -> dict:
    """Return the theme, font, sizes and colours for programs, all filled in."""
    app = dict(style.get("app", {}))
    chosen = app.pop("colors", {})
    can_be_dark = {"page", "surface", "text"} <= style.get("colors_dark", {}).keys()
    theme = app.pop("theme", "dark" if can_be_dark else "light")
    if theme not in STATUS:
        raise StyleError('theme under [app] must be "dark" or "light".')
    font = app.pop("font", style["font"]["main"][0])
    if not isinstance(font, str):
        raise StyleError("font under [app] must be the name of one font.")
    sizes = {name: app.pop(name, size) for name, size in SIZES.items()}
    if app:
        raise StyleError(f"[app] can't have {', '.join(sorted(app))}.")
    for name, size in sizes.items():
        if type(size) is not int or not 0 <= size <= 100:
            raise StyleError(f"{name} under [app] must be a whole number from 0 to 100.")

    colors = app_colors(style, theme, chosen)
    return {"theme": theme, "font": font} | sizes | {"colors": colors}


def app_colors(style: dict, theme: str, chosen: dict[str, str]) -> dict[str, str]:
    """Return every colour of a program. Those the style chooses come first."""
    for role, value in chosen.items():
        if not re.fullmatch("[0-9A-Fa-f]{6}", str(value)):
            raise StyleError(f"The colour {role} under [app.colors] must look like 005049.")
    light, dark = style["colors"], style.get("colors_dark", {})
    if theme == "dark":
        base = {"page": "17181B", "surface": "23252B", "text": "F0F0F2"} | dark
        base = {"primary": light["primary"], **base}
    else:
        base = {"page": light["tint"], "surface": "FFFFFF", "text": "1A1A1A", **light}
    colors: dict[str, str] = {}

    def add(role: str, value: str) -> str:
        """Use the style's own choice, or else this value, which can build on earlier ones."""
        colors[role] = chosen.get(role, value).upper()
        return colors[role]

    page, card = add("page", base["page"]), add("card", base["surface"])
    text = add("text", base["text"])
    add("muted", mixed(text, card, 0.3))
    add("field", mixed(page, "000000", 0.25) if theme == "dark" else card)
    add("button", mixed(card, text, 0.12))
    add("hover", mixed(card, text, 0.22))
    add("line", base.get("rule") or mixed(card, text, 0.2))
    main = add("main", base["primary"])
    add("main_text", max("FFFFFF", "000000", key=lambda colour: contrast(colour, main)))
    add("main_hover", mixed(main, text, 0.18))
    add("focus", text)
    for role, value in STATUS[theme].items():
        add(role, value)
    add("none", colors["button"])
    add("none_text", colors["muted"])
    if unknown := chosen.keys() - colors.keys():
        raise StyleError(f"[app.colors] can't have {', '.join(sorted(unknown))}.")
    return colors


def hard_to_read(colors: dict[str, str]) -> list[str]:
    """Return the texts that don't stand out enough from what is behind them."""
    return [
        f"{front} on {back} ({contrast(colors[front], colors[back]):.1f})"
        for front, back in READABLE
        if contrast(colors[front], colors[back]) < ENOUGH_CONTRAST
    ]


def for_programs(values: dict) -> dict:
    """Return the values for style.json."""
    return values | {"colors": {role: f"#{value}" for role, value in values["colors"].items()}}


def as_css(values: dict) -> list[str]:
    """Return the values as CSS variables, for websites that should look like the programs."""
    lines = [f"  --app-font: {json.dumps(values['font'], ensure_ascii=False)};"]
    lines.append(f"  --app-size: {values['size']}pt;")
    lines += [
        f"  --app-{name.replace('_', '-')}: {values[name]}px;" for name in SIZES if name != "size"
    ]
    lines += [f"  --app-{role.replace('_', '-')}: #{c};" for role, c in values["colors"].items()]
    return lines


def as_python(template: str, values: dict) -> str:
    """Return the file for Python programs. The values are those from style.json."""
    before, rest = template.split(START, 1)
    after = rest.split(END, 1)[1]
    constants = {role.upper(): value for role, value in values["colors"].items()}
    constants |= {
        "FONT": values["font"],
        "SIZE": values["size"],
        "GAP": values["gap"],
        "PAD": values["padding"],
        "CORNER": values["corner"],
        "CARD_CORNER": values["card_corner"],
    }
    lines = [
        f"{name} = {json.dumps(value, ensure_ascii=False)}" for name, value in constants.items()
    ]
    return "\n".join([f"{before}{START}", *lines, f"{END}{after}"])
