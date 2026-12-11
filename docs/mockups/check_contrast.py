"""Verify the mockup's semantic foreground, control, and reader token pairs."""

from pathlib import Path
import re


CSS = Path(__file__).with_name("theme.css").read_text()


def tokens(selector):
    block = re.search(re.escape(selector) + r"\s*\{([^}]+)\}", CSS).group(1)
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block))


def rgb(value):
    if value.startswith("#"):
        digits = value[1:]
        if len(digits) == 3:
            digits = "".join(char * 2 for char in digits)
        return tuple(int(digits[index:index + 2], 16) for index in (0, 2, 4))
    parts = re.findall(r"[\d.]+", value)
    return tuple(map(int, parts[:3]))


def mix(foreground, background, opacity):
    return tuple(a * opacity + b * (1 - opacity) for a, b in zip(foreground, background))


def luminance(color):
    channels = [channel / 255 for channel in color]
    linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in channels]
    return sum(value * weight for value, weight in zip(linear, (.2126, .7152, .0722)))


def ratio(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


def main():
    results = {"text": [], "controls": []}
    for mode in ("light", "dark"):
        palette = tokens(":root")
        if mode == "dark":
            palette.update(tokens(':root[data-theme="dark"]'))

        def pair(foreground, background, threshold, label=None):
            kind = "text" if threshold == 4.5 else "controls"
            name = f"{mode} {label or foreground + '/' + background}"
            score = ratio(rgb(palette[foreground]), rgb(palette[background]))
            results[kind].append((score, name))
            assert score >= threshold, (name, round(score, 2), threshold)

        for surface in ("surface", "surface-low", "surface-container", "surface-high", "surface-highest", "surface-variant"):
            pair("on-surface", surface, 4.5)
            pair("on-surface-variant", surface, 4.5)
            pair("focus", surface, 3)
        for role in ("primary", "secondary", "tertiary"):
            for surface in (role, role + "-container"):
                pair("on-" + surface, surface, 4.5)
        for surface in ("surface", "surface-low"):
            pair("primary", surface, 4.5)
            pair("error", surface, 4.5)
        for surface in ("surface", "surface-low", "surface-high", "surface-highest"):
            pair("outline", surface, 3)
        pair("primary", "surface-highest", 3, "progress fill/track")
        for button_role in ("primary", "tertiary"):
            hover = mix(rgb(palette["on-" + button_role]), rgb(palette[button_role]), .1)
            score = ratio(rgb(palette["on-" + button_role]), hover)
            name = f"{mode} {button_role} hover text"
            results["text"].append((score, name))
            assert score >= 4.5, (name, round(score, 2))

        normal = dict(palette)
        for paper in ("match", "sepia"):
            palette = dict(normal)
            if paper == "sepia":
                palette.update(tokens(':root[data-paper="sepia"]'))
            pair("reader-ink", "reader-paper", 4.5, f"{paper} reader text")
            pair("reader-muted", "reader-paper", 4.5, f"{paper} reader metadata")
            pair("reader-mark", "reader-paper", 3, f"{paper} reader focus")
            for color in ("rose", "sage", "amber"):
                selected = dict(palette)
                if color != "rose":
                    suffix = f'[data-highlight="{color}"]'
                    selector = f':root{suffix}'
                    if mode == "dark":
                        selector = ':root[data-theme="dark"]' + ('[data-paper="sepia"]' if paper == "sepia" else "") + suffix
                    selected.update(tokens(selector))
                alpha = float(selected["highlight"].split("/")[-1].strip(" )%")) / 100
                background = mix(rgb(selected["highlight"]), rgb(selected["reader-paper"]), alpha)
                for fg, bg, threshold, kind in [
                    ("reader-ink", background, 4.5, "text"),
                    ("reader-ink", rgb(selected["highlight-word"]), 4.5, "text"),
                    ("reader-mark", background, 3, "controls"),
                    ("reader-mark", rgb(selected["highlight-word"]), 3, "controls"),
                ]:
                    score = ratio(rgb(selected[fg]), bg)
                    name = f"{mode} {paper} {color} {fg} on highlight"
                    results[kind].append((score, name))
                    assert score >= threshold, (name, round(score, 2), threshold)

    for kind, scores in results.items():
        score, name = min(scores)
        print(f"{len(scores)} {kind} pairings passed. Lowest {score:.2f}:1 ({name}).")


if __name__ == "__main__":
    main()
