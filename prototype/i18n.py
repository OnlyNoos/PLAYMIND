"""English and Spanish presentation strings. Domain identifiers stay language independent."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from functools import lru_cache
import ctypes
import json
import locale
import os
from pathlib import Path

LANGUAGES = ("auto", "en", "es")
_current = ContextVar("playmind_language", default="es")


@lru_cache(maxsize=1)
def english():
    return json.loads((Path(__file__).with_name("ui") / "translations.en.json").read_text(encoding="utf-8"))


def system_language():
    if os.name == "nt":
        try:
            return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        except (AttributeError, OSError):
            pass
    return locale.getlocale()[0] or ""


def detect_language(accept_language=""):
    choices = []
    for entry in accept_language.split(","):
        name, _, parameters = entry.strip().partition(";")
        try:
            weight = float(parameters.strip().removeprefix("q=")) if parameters else 1.0
        except ValueError:
            continue
        if 0 < weight <= 1:
            choices.append((weight, name.lower().replace("_", "-").split("-")[0]))
    for _, code in sorted(choices, key=lambda x: -x[0]):
        if code in ("en", "es"):
            return code
    return "en"


def language():
    return _current.get()


@contextmanager
def using(code):
    token = _current.set(code)
    try:
        yield
    finally:
        _current.reset(token)


def tr(message, *values):
    text = english().get(message, message) if language() == "en" else message
    return text.format(*values) if values else text


def number(value, decimals=0):
    formatted = f"{value:,.{decimals}f}"
    return formatted.translate(str.maketrans(",.", ".,")) if language() == "es" else formatted


def short_date(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%d/%m" if language() == "es" else "%b %d")
