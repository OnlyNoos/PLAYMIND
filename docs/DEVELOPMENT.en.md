# Developing PLAYMIND

PLAYMIND is a Python desktop app with a local WebView2 interface. The browser version uses the same server and data model. It only listens on the loopback interface.

| Area | Source |
| --- | --- |
| Recommendation and taste model | [prototype/engine.py](../prototype/engine.py) |
| Library, preferences, and feedback service | [prototype/service.py](../prototype/service.py) |
| Local HTTP server and browser entry point | [prototype/ui.py](../prototype/ui.py) |
| Desktop window and system tray | [prototype/desktop.py](../prototype/desktop.py) |
| Local launcher scanning and public game metadata | [spike/](../spike/) |
| Windows packaging with PyInstaller and Inno Setup | [build/](../build/) |

Spanish source phrases and their English translations share a [catalog](../prototype/ui/translations.en.json). The local server translates game explanations and sends the chosen language and catalog to the interface. Use `tr` in Python and `t` in JavaScript, and keep numeric placeholders such as `{0}` in both versions. Add plain HTML labels to the catalog as well. Leave protocol keys, user collection names, official game names, and Steam tag identifiers unchanged.

Preferences are stored in the user's local state file. Automatic language uses the Windows display language on desktop or the browser's preferred languages in the browser edition. A manual selection takes precedence. The [localization tests](../prototype/tests/test_i18n.py) cover language detection, persistence, runtime text, and catalog coverage.

Run the command-line interface with `py -3.12 prototype/cli.py --lang en` after scanning a library. English commands include `recommend`, `reroll`, `search`, `profile`, and `diagnostics`. Existing Spanish commands are also supported.

Earlier [product notes](01-product-definition.md), the [original recommendation design](02-recommendation-engine.md), and the [simulated usage study](estudio-uso-5-meses/seguimiento-0.7.md) remain available in Spanish. The study used fictional users and synthetic libraries.
