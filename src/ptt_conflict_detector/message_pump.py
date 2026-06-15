from __future__ import annotations

WM_QUIT = 0x0012


def _default_win32():
    import win32gui

    return win32gui


class MessagePump:
    def __init__(self, win32=None):
        self._win32 = win32
        self._loader = _default_win32

    def _gui(self):
        if self._win32 is None:
            self._win32 = self._loader()
        return self._win32

    def run(self):
        gui = self._gui()
        while True:
            status, msg = gui.GetMessage(None, 0, 0)
            if status == 0:
                return
            gui.TranslateMessage(msg)
            gui.DispatchMessage(msg)

    def post_quit(self, exit_code=0):
        self._gui().PostQuitMessage(exit_code)
