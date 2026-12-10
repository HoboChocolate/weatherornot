"""
A stand-in for tkinter, so the interface can be built and clicked in a
headless test run.

This is not an emulator - it draws nothing and knows nothing about Tk's own
option names. What it does catch is every Python-level mistake in the UI:
typos, wrong attribute names, bad call signatures, handlers that blow up on
a click, state that doesn't update. Those are the bugs that would otherwise
only show up on a real machine at 6am.

Install it with ``install()`` before importing anything that imports tkinter.
"""

from __future__ import annotations

import sys
import types
from typing import Any, Callable, Dict, List, Optional, Tuple


class TclError(Exception):
    pass


class Event:
    def __init__(self, **kw):
        self.x = kw.get("x", 0)
        self.y = kw.get("y", 0)
        self.width = kw.get("width", 0)
        self.height = kw.get("height", 0)
        self.delta = kw.get("delta", 0)
        self.num = kw.get("num", 1)
        self.keysym = kw.get("keysym", "")
        self.widget = kw.get("widget")


class _Var:
    def __init__(self, master=None, value=None, name=None):
        self._value = value if value is not None else self._default
        self._traces: List[Callable] = []

    def get(self):
        return self._value

    def set(self, value):
        self._value = value
        for callback in self._traces:
            callback()

    def trace_add(self, mode, callback):
        self._traces.append(lambda *a: callback(None, None, mode))


class StringVar(_Var):
    _default = ""


class IntVar(_Var):
    _default = 0


class DoubleVar(_Var):
    _default = 0.0


class BooleanVar(_Var):
    _default = False


def normalise_sequence(sequence):
    """Tk treats <Button-1> and <ButtonPress-1> as the same event."""
    if not isinstance(sequence, str):
        return sequence
    return sequence.replace("<ButtonPress-", "<Button-")


class Misc:
    """Everything a widget can do, as far as this app is concerned."""

    _next_item_id = [0]
    pending: List[Tuple[int, Callable, tuple]] = []

    def __init__(self, master=None, **kw):
        self.master = master
        self._options: Dict[str, Any] = dict(kw)
        self._children: List["Misc"] = []
        self._bindings: Dict[str, List[Callable]] = {}
        self._items: List[Dict[str, Any]] = []
        self._exists = True
        self._packed = False
        if isinstance(master, Misc):
            master._children.append(self)

    # -- options ---------------------------------------------------------
    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            self._options.update(cnf)
        self._options.update(kw)
        return self._options

    config = configure

    def cget(self, key):
        return self._options.get(key, "")

    def __setitem__(self, key, value):
        self._options[key] = value

    def __getitem__(self, key):
        return self._options.get(key, "")

    def keys(self):
        return list(self._options)

    # -- geometry managers ------------------------------------------------
    def pack(self, **kw):
        self._packed = True
        return self

    def pack_forget(self):
        self._packed = False

    def pack_propagate(self, flag=True):
        return None

    def grid(self, **kw):
        self._packed = True
        return self

    def grid_forget(self):
        self._packed = False

    def grid_remove(self):
        self._packed = False

    def grid_columnconfigure(self, *a, **kw):
        return None

    def grid_rowconfigure(self, *a, **kw):
        return None

    columnconfigure = grid_columnconfigure
    rowconfigure = grid_rowconfigure

    def place(self, **kw):
        self._packed = True
        return self

    def place_forget(self):
        self._packed = False

    def grid_propagate(self, flag=True):
        return None

    # -- hierarchy ---------------------------------------------------------
    def winfo_children(self):
        return list(self._children)

    def winfo_exists(self):
        return 1 if self._exists else 0

    def winfo_width(self):
        return int(self._options.get("width", 100) or 100)

    def winfo_height(self):
        return int(self._options.get("height", 100) or 100)

    def winfo_reqwidth(self):
        return self.winfo_width()

    def winfo_reqheight(self):
        return self.winfo_height()

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def winfo_rootx(self):
        return 0

    def winfo_rooty(self):
        return 0

    def winfo_toplevel(self):
        return self

    def destroy(self):
        for child in list(self._children):
            child.destroy()
        self._exists = False
        if isinstance(self.master, Misc) and self in self.master._children:
            self.master._children.remove(self)

    def update(self):
        return None

    def update_idletasks(self):
        return None

    def lift(self, *a):
        return None

    def lower(self, *a):
        return None

    def focus_set(self):
        return None

    def focus_force(self):
        return None

    def bell(self):
        return None

    # -- events -------------------------------------------------------------
    def bind(self, sequence=None, func=None, add=None):
        self._bindings.setdefault(normalise_sequence(sequence), []).append(func)
        return "binding"

    def bind_all(self, sequence=None, func=None, add=None):
        return self.bind(sequence, func, add)

    def unbind(self, sequence, funcid=None):
        self._bindings.pop(normalise_sequence(sequence), None)

    def event_generate(self, sequence, **kw):
        self.fire(sequence, **kw)

    def fire(self, sequence: str, **kw):
        """Test helper: run every handler bound to ``sequence``."""
        event = Event(**kw)
        event.widget = self
        results = []
        for handler in self._bindings.get(normalise_sequence(sequence), []):
            if handler is not None:
                results.append(handler(event))
        return results

    # -- the event loop -----------------------------------------------------
    def after(self, ms, func=None, *args):
        if func is not None:
            try:
                delay = int(ms)
            except (TypeError, ValueError):
                delay = 0
            Misc.pending.append((delay, func, args))
        return "after#%d" % len(Misc.pending)

    def after_idle(self, func=None, *args):
        return self.after(0, func, *args)

    def after_cancel(self, identifier):
        return None

    def mainloop(self, n=0):
        return None

    def quit(self):
        return None

    # -- window bits --------------------------------------------------------
    def title(self, text=None):
        if text is not None:
            self._options["title"] = text
        return self._options.get("title", "")

    def geometry(self, spec=None):
        if spec is not None:
            self._options["geometry"] = spec
        return self._options.get("geometry", "200x200")

    def minsize(self, *a):
        return None

    def maxsize(self, *a):
        return None

    def resizable(self, *a):
        return None

    def protocol(self, name=None, func=None):
        self._options["protocol_" + str(name)] = func

    def attributes(self, *a):
        return None

    def iconphoto(self, *a):
        return None

    def wm_attributes(self, *a):
        return None

    def deiconify(self):
        return None

    def withdraw(self):
        return None

    def transient(self, *a):
        return None

    def grab_set(self):
        return None

    def grab_release(self):
        return None


class Widget(Misc):
    pass


class Tk(Misc):
    def __init__(self, *a, **kw):
        super().__init__(None, **kw)
        self.tk = types.SimpleNamespace(call=lambda *args: "")


class Toplevel(Misc):
    pass


class Frame(Widget):
    pass


class LabelFrame(Widget):
    pass


class Label(Widget):
    pass


class Button(Widget):
    def invoke(self):
        command = self._options.get("command")
        if command:
            return command()


class Entry(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self._text = ""

    def get(self):
        variable = self._options.get("textvariable")
        if isinstance(variable, _Var):
            return variable.get()
        return self._text

    def insert(self, index, text):
        self._text = (self._text or "") + str(text)

    def delete(self, first, last=None):
        self._text = ""


class Text(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self._text = ""

    def insert(self, index, text, *tags):
        self._text += str(text)

    def delete(self, first, last=None):
        self._text = ""

    def get(self, first="1.0", last="end"):
        return self._text

    def see(self, index):
        return None

    def tag_configure(self, *a, **kw):
        return None

    tag_config = tag_configure

    def yview(self, *a):
        return None

    def yview_moveto(self, *a):
        return None


class Listbox(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self._rows: List[str] = []
        self._selection: List[int] = []

    def insert(self, index, *items):
        for item in items:
            self._rows.append(str(item))

    def delete(self, first, last=None):
        self._rows = []

    def size(self):
        return len(self._rows)

    def selection_set(self, first, last=None):
        self._selection = [first]

    def curselection(self):
        return tuple(self._selection)

    def get(self, first, last=None):
        try:
            return self._rows[first]
        except IndexError:
            return ""

    def see(self, index):
        return None


class Scrollbar(Widget):
    def set(self, *a):
        return None


class Canvas(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self._scroll_region = None

    def _new_item(self, kind, coords, kw):
        Misc._next_item_id[0] += 1
        item = {"id": Misc._next_item_id[0], "kind": kind,
                "coords": list(coords), "options": dict(kw)}
        self._items.append(item)
        return item["id"]

    def create_line(self, *coords, **kw):
        return self._new_item("line", _flatten(coords), kw)

    def create_rectangle(self, *coords, **kw):
        return self._new_item("rectangle", _flatten(coords), kw)

    def create_oval(self, *coords, **kw):
        return self._new_item("oval", _flatten(coords), kw)

    def create_arc(self, *coords, **kw):
        return self._new_item("arc", _flatten(coords), kw)

    def create_polygon(self, *coords, **kw):
        flat = _flatten(coords)
        if len(flat) < 6:
            raise TclError("create_polygon needs at least 3 points")
        return self._new_item("polygon", flat, kw)

    def create_text(self, *coords, **kw):
        return self._new_item("text", _flatten(coords), kw)

    def create_image(self, *coords, **kw):
        return self._new_item("image", _flatten(coords), kw)

    def create_window(self, *coords, **kw):
        return self._new_item("window", _flatten(coords), kw)

    def delete(self, *tags):
        if "all" in tags:
            self._items = []
        else:
            wanted = set(tags)
            self._items = [i for i in self._items if i["id"] not in wanted]

    def coords(self, item, *args):
        for entry in self._items:
            if entry["id"] == item:
                if args:
                    entry["coords"] = _flatten(args)
                return entry["coords"]
        return []

    def itemconfigure(self, item, **kw):
        for entry in self._items:
            if entry["id"] == item:
                entry["options"].update(kw)
        return None

    itemconfig = itemconfigure

    def itemcget(self, item, key):
        for entry in self._items:
            if entry["id"] == item:
                return entry["options"].get(key, "")
        return ""

    def tag_bind(self, *a, **kw):
        return None

    def bbox(self, *a):
        return (0, 0, self.winfo_width(), self.winfo_height())

    def configure(self, cnf=None, **kw):
        if "scrollregion" in kw:
            self._scroll_region = kw["scrollregion"]
        return super().configure(cnf, **kw)

    config = configure

    def yview(self, *a):
        return None

    def yview_moveto(self, fraction):
        return None

    def yview_scroll(self, number, what):
        return None

    def xview(self, *a):
        return None

    def canvasy(self, y, gridspacing=None):
        return y

    def canvasx(self, x, gridspacing=None):
        return x

    # -- test helpers --------------------------------------------------------
    def texts(self) -> List[str]:
        return [str(i["options"].get("text", "")) for i in self._items
                if i["kind"] == "text"]

    def item_count(self, kind: Optional[str] = None) -> int:
        if kind is None:
            return len(self._items)
        return sum(1 for i in self._items if i["kind"] == kind)

    def fills(self) -> List[str]:
        return [str(i["options"].get("fill", "")) for i in self._items]


def _flatten(coords) -> List[float]:
    flat: List[float] = []
    for value in coords:
        if isinstance(value, (list, tuple)):
            flat.extend(_flatten(value))
        else:
            flat.append(value)
    return flat


# --------------------------------------------------------------------------
# Module assembly
# --------------------------------------------------------------------------

_FONT_FAMILIES = ("DejaVu Sans", "DejaVu Sans Mono", "Liberation Sans", "Ubuntu")


def _build_module() -> types.ModuleType:
    module = types.ModuleType("tkinter")
    for name, value in globals().items():
        if name.startswith("_"):
            continue
        setattr(module, name, value)
    for constant in ("N", "S", "E", "W", "NE", "NW", "SE", "SW", "CENTER",
                     "LEFT", "RIGHT", "TOP", "BOTTOM", "BOTH", "X", "Y",
                     "NONE", "HORIZONTAL", "VERTICAL", "END", "INSERT",
                     "DISABLED", "NORMAL", "ACTIVE", "FLAT", "SUNKEN",
                     "RAISED", "SOLID", "GROOVE", "RIDGE", "WORD", "CHAR",
                     "SINGLE", "MULTIPLE", "BROWSE", "EXTENDED"):
        setattr(module, constant, constant.lower())

    font_module = types.ModuleType("tkinter.font")
    font_module.families = lambda root=None, displayof=None: _FONT_FAMILIES
    font_module.nametofont = lambda name, root=None: types.SimpleNamespace(
        actual=lambda: {"family": "DejaVu Sans", "size": 10},
        configure=lambda **kw: None, cget=lambda k: 10)

    class _Font:
        def __init__(self, *a, **kw):
            self._kw = kw

        def measure(self, text):
            return len(str(text)) * 7

        def metrics(self, *a):
            return 14

        def actual(self):
            return {"family": "DejaVu Sans", "size": 10}

        def configure(self, **kw):
            self._kw.update(kw)

        def cget(self, key):
            return self._kw.get(key, 10)

    font_module.Font = _Font
    module.font = font_module

    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.calls = []
    for function in ("showinfo", "showwarning", "showerror"):
        messagebox.__dict__[function] = (
            lambda title=None, message=None, _f=function, **kw:
            messagebox.calls.append((_f, title, message)))
    messagebox.askyesno = lambda title=None, message=None, **kw: True
    messagebox.askokcancel = lambda title=None, message=None, **kw: True
    module.messagebox = messagebox

    ttk_module = types.ModuleType("tkinter.ttk")
    for name in ("Frame", "Label", "Button", "Entry", "Notebook", "Combobox",
                 "Checkbutton", "Spinbox", "Separator", "LabelFrame",
                 "Scrollbar", "Progressbar", "Style", "Treeview"):
        setattr(ttk_module, name, type(name, (Widget,), {}))
    module.ttk = ttk_module

    return module, font_module, messagebox, ttk_module


def install() -> types.ModuleType:
    """Put the fake tkinter into sys.modules. Call before importing the UI."""
    module, font_module, messagebox, ttk_module = _build_module()
    sys.modules["tkinter"] = module
    sys.modules["tkinter.font"] = font_module
    sys.modules["tkinter.messagebox"] = messagebox
    sys.modules["tkinter.ttk"] = ttk_module
    return module


def run_pending(limit: int = 500, max_delay: Optional[int] = None) -> int:
    """Flush queued ``after`` callbacks. Returns how many ran.

    Capped, because the app's own clock reschedules itself forever. With
    ``max_delay``, callbacks that asked to wait longer than that are left
    queued - which is what lets a test see a twelve-second alarm actually
    ringing instead of already stopped.
    """
    ran = 0
    while ran < limit:
        index = None
        for position, (delay, _func, _args) in enumerate(Misc.pending):
            if max_delay is None or delay <= max_delay:
                index = position
                break
        if index is None:
            break
        _delay, func, args = Misc.pending.pop(index)
        func(*args)
        ran += 1
    return ran


def clear_pending() -> None:
    Misc.pending.clear()


def walk(widget, kinds=None) -> List[Misc]:
    """Every descendant widget, optionally filtered by class."""
    found: List[Misc] = []
    if widget is None:
        return found
    stack = [widget]
    while stack:
        current = stack.pop()
        if kinds is None or isinstance(current, kinds):
            found.append(current)
        stack.extend(getattr(current, "_children", []))
    return found


def all_text(widget) -> str:
    """Every bit of text drawn anywhere in a subtree - for assertions."""
    chunks: List[str] = []
    if widget is None:
        return ""
    for item in walk(widget):
        if isinstance(item, Canvas):
            chunks.extend(item.texts())
        value = getattr(item, "_options", {}).get("text")
        if value:
            chunks.append(str(value))
    return "\n".join(chunks)
