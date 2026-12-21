# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT

"""key_reader.py -- wait for one keypress (no Enter needed) with prompt_toolkit.

questionary can't do single-keypress menus, so the settings screen uses this.
Key names: "1".."9" and letters (lower-cased), "escape", "enter".
"""

from prompt_toolkit.application import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.layout import Layout
from prompt_toolkit.layout.containers import Window

# prompt_toolkit waits this long after a lone Esc to see if an escape sequence
# follows (its default is 0.5 s, which makes Esc feel slow).
ESC_TIMEOUT = 0.05


def read_key(allowed: set[str], *, input=None, output=None) -> str:
    """Wait for one key whose name is in `allowed`; all other keys are ignored.

    Ctrl+C raises KeyboardInterrupt. `input`/`output` are for tests.
    """
    bindings = KeyBindings()

    @bindings.add(Keys.Any)
    def _any(event):
        data = event.key_sequence[0].data
        if len(data) == 1:
            name = data.lower()
            if name in allowed:
                event.app.exit(result=name)

    @bindings.add(Keys.Escape, eager=True)
    def _escape(event):
        if "escape" in allowed:
            event.app.exit(result="escape")

    @bindings.add(Keys.ControlM)
    def _enter(event):
        if "enter" in allowed:
            event.app.exit(result="enter")

    @bindings.add(Keys.ControlC)
    def _ctrl_c(event):
        event.app.exit(exception=KeyboardInterrupt())

    app = Application(
        layout=Layout(Window()),
        key_bindings=bindings,
        input=input,
        output=output,
        full_screen=False,
    )
    app.ttimeoutlen = ESC_TIMEOUT
    return app.run()
