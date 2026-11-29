#!/usr/bin/env python3
"""Merge themes/overrides/<theme>.toml into installed Fancygotchi themes.

Run by scripts/install-fancygotchi.sh (as root, with /opt/pwnagotchi/bin/python, which
has the toml library):

    apply-theme-overrides.py <overrides dir> <installed themes dir>

An override is a partial theme config, usually [theme.widget.<name>] tables with a new
position. It is deep-merged into every layout file Fancygotchi could load for the
320x170 Cardputer screen: the theme's size-independent config/*.toml, and
config/320x170/*.toml if present. Keys not in the override are left as they are.
The theme files are rewritten without their comments; the install script recopies
themes from the source checkout on every run, so the originals are never lost.
"""
import pathlib
import sys

import toml


def load(path):
    with open(path, encoding="utf-8") as f:
        return toml.load(f)


def deep_merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def layout_files(theme_dir):
    cfg = theme_dir / "config"
    files = sorted(cfg.glob("*.toml"))
    files += sorted((cfg / "320x170").glob("*.toml"))
    return files


def main():
    overrides_dir, themes_dir = map(pathlib.Path, sys.argv[1:3])
    for override in sorted(overrides_dir.glob("*.toml")):
        theme_dir = themes_dir / override.stem
        if not theme_dir.is_dir():
            print(f"{override.stem}: theme not installed, skipped")
            continue
        extra = load(override)
        targets = layout_files(theme_dir)
        if not targets:
            print(f"{override.stem}: no layout file found, skipped")
            continue
        for target in targets:
            merged = deep_merge(load(target), extra)
            target.write_text(toml.dumps(merged), encoding="utf-8")
        widgets = ", ".join(extra.get("theme", {}).get("widget", {}))
        print(f"{override.stem}: applied ({widgets}) to {len(targets)} layout file(s)")


if __name__ == "__main__":
    main()
