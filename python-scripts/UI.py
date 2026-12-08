from __future__ import annotations

import importlib.util
import csv
import os
import queue
import sqlite3
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import font as tkfont
from types import SimpleNamespace
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter_unblur import Tk as DpiTk
from typing import Any, Callable

PARSER_PATH = Path(__file__).with_name("parser.py")
GRAPHICS_PATH = Path(__file__).with_name("ui_graphics.py")
PROVIDER_PATH = Path(__file__).with_name("providers.py")
TEXT_DOCUMENT_PATTERNS = "*.txt *.md *.rst *.csv *.tsv *.json *.xml *.html *.htm *.yaml *.yml *.toml"
TEXT_DOCUMENT_EXTENSIONS = {
    ".txt", ".md", ".rst", ".csv", ".tsv", ".json", ".xml",
    ".html", ".htm", ".yaml", ".yml", ".toml",
}
_PARSER_MODULE: Any | None = None
_GRAPHICS_MODULE: Any | None = None
_PROVIDER_MODULE: Any | None = None
GOLD = "#fffdde"
INK = "#242424"
PANEL = "#1b1b1b"
CANVAS_BACKGROUND = "#121212"
BLUE = "#275bef"
TEXT = "#ededed"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 780
BASE_WIDTH = 567
BASE_HEIGHT = 573


def _scale_geometry(root: tk.Tk, geometry: str) -> str:
    return root.scale_geometry(geometry) if hasattr(root, "scale_geometry") else geometry


def _scale_value(root: tk.Tk, value: int) -> int:
    return root.scale_value(value) if hasattr(root, "scale_value") else value


def _place_canvas(canvas: tk.Canvas, x: int, y: int, width: int, height: int, window: tk.Widget) -> int:
    sx, sy = WINDOW_WIDTH / BASE_WIDTH, WINDOW_HEIGHT / BASE_HEIGHT
    return canvas.create_window(round(x * sx), round(y * sy),
                                width=round(width * sx), height=round(height * sy), window=window)


def _bind_canvas(canvas: tk.Canvas, sequence: str, handler: Callable[..., Any]) -> None:
    def dispatch(event: tk.Event) -> None:
        mapped = SimpleNamespace(
            x=round(event.x * BASE_WIDTH / WINDOW_WIDTH),
            y=round(event.y * BASE_HEIGHT / WINDOW_HEIGHT),
        )
        handler(mapped)
    canvas.bind(sequence, dispatch)


def _load_parser_module() -> Any:
    global _PARSER_MODULE
    if _PARSER_MODULE is None:
        spec = importlib.util.spec_from_file_location("text_relation_parser_ui_parser", PARSER_PATH)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load parser module from {PARSER_PATH}")
        _PARSER_MODULE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_PARSER_MODULE)
    return _PARSER_MODULE


def _load_graphics_module() -> Any:
    global _GRAPHICS_MODULE
    if _GRAPHICS_MODULE is None:
        spec = importlib.util.spec_from_file_location("text_relation_parser_ui_graphics", GRAPHICS_PATH)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load graphics module from {GRAPHICS_PATH}")
        _GRAPHICS_MODULE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_GRAPHICS_MODULE)
    return _GRAPHICS_MODULE


def _load_provider_module() -> Any:
    global _PROVIDER_MODULE
    if _PROVIDER_MODULE is None:
        spec = importlib.util.spec_from_file_location("text_relation_parser_ui_providers", PROVIDER_PATH)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load provider module from {PROVIDER_PATH}")
        _PROVIDER_MODULE = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = _PROVIDER_MODULE
        spec.loader.exec_module(_PROVIDER_MODULE)
    return _PROVIDER_MODULE


class TextRelationParserApp:
    def __init__(
        self,
        root: tk.Tk,
        provider: str = "",
        api_key: str = "",
        model_id: str = "",
        on_back: Callable[[], None] | None = None,
        model_options: list[str] | None = None,
    ) -> None:
        self.root = root
        self.on_back = on_back
        self.root.title("Text-Relation Parser")
        self.root.geometry(_scale_geometry(self.root, "1280x820"))
        self.root.minsize(_scale_value(self.root, 960), _scale_value(self.root, 680))
        self.root.resizable(True, True)
        self.root.configure(bg=CANVAS_BACKGROUND)

        self.provider = provider
        self.api_key = api_key
        self.model_id = model_id
        self.model_options = model_options or ([model_id] if model_id else [])
        self.database_backend = "csv"
        self.mysql_config: dict[str, Any] | None = None
        self.source = ""
        self.prepared_payload = ""
        self._result_queue: queue.Queue[tuple[bool, Any]] = queue.Queue()
        if api_key:
            self._draw_database_choice_screen()
        else:
            self._draw_welcome_screen()

    def _draw_shell(self) -> tk.Canvas:
        canvas = tk.Canvas(self.root, bg=CANVAS_BACKGROUND, highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        return canvas

    def _build_form(self, title: str, subtitle: str, step: str) -> tk.Frame:
        for child in self.root.winfo_children():
            child.destroy()
        shell = tk.Frame(self.root, bg=CANVAS_BACKGROUND)
        shell.pack(fill="both", expand=True)
        rail = tk.Frame(shell, bg="#181818", width=235, padx=26, pady=30,
                        highlightthickness=1, highlightbackground="#303030")
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        tk.Label(rail, text="WORKFLOW", bg="#181818", fg="#888888",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(8, 10))
        tk.Label(rail, text=step, bg="#242424", fg=GOLD, anchor="w", padx=12, pady=11,
                 font=("Segoe UI", 10, "bold")).pack(fill="x")
        tk.Frame(rail, bg="#383838", height=1).pack(fill="x", pady=24)
        tk.Label(rail, text="PRIVATE WORKSPACE", bg="#181818", fg="#a6a6a6",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")

        main = tk.Frame(shell, bg=CANVAS_BACKGROUND, padx=38, pady=30)
        main.pack(side="left", fill="both", expand=True)
        header = tk.Frame(main, bg="#242424", padx=28, pady=22,
                          highlightthickness=1, highlightbackground="#383838")
        header.pack(fill="x", pady=(0, 24))
        tk.Label(header, text=title, bg="#242424", fg=TEXT,
                 font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(header, text=subtitle, bg="#242424", fg="#a6a6a6",
                 font=("Segoe UI", 11)).pack(anchor="w", pady=(5, 0))
        content = tk.Frame(main, bg=CANVAS_BACKGROUND)
        content.pack(fill="both", expand=True)
        return content

    @staticmethod
    def _form_button(parent: tk.Widget, label: str, command: Callable[[], Any],
                     secondary: bool = False) -> tk.Button:
        return tk.Button(
            parent, text=label, command=command,
            bg="#303030" if secondary else BLUE, fg=GOLD if secondary else TEXT,
            activebackground="#404040" if secondary else "#1b4cdb",
            activeforeground=GOLD if secondary else TEXT,
            relief="flat", bd=0, padx=22, pady=12,
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            highlightthickness=1, highlightbackground="#454545" if secondary else BLUE,
        )

    @staticmethod
    def _form_card(parent: tk.Widget) -> tk.Frame:
        card = tk.Frame(parent, bg="#242424", padx=28, pady=26,
                        highlightthickness=1, highlightbackground="#383838")
        card.pack(fill="x", anchor="nw")
        return card

    def _set_art(self, canvas: tk.Canvas, **options: Any) -> int:
        """Render the dark shell and place real Tk buttons over the artwork."""
        buttons = options.pop("buttons", ())
        for key in ("title_y", "subtitle_y"):
            if key in options:
                options[key] = round(options[key] * WINDOW_HEIGHT / BASE_HEIGHT)
        if "title_size" in options:
            options["title_size"] = round(options["title_size"] * 1.35)
        image = _load_graphics_module().render_screen(WINDOW_WIDTH, WINDOW_HEIGHT, **options)
        canvas.art_image = image
        if hasattr(canvas, "art_item"):
            canvas.itemconfigure(canvas.art_item, image=image)
        else:
            canvas.art_item = canvas.create_image(0, 0, image=image, anchor="nw")
        for control in getattr(canvas, "native_controls", []):
            control.destroy()
        canvas.native_controls = []
        for spec in buttons:
            x1, y1, x2, y2 = spec["bounds"]
            sx, sy = WINDOW_WIDTH / BASE_WIDTH, WINDOW_HEIGHT / BASE_HEIGHT
            x1, x2 = round(x1 * sx), round(x2 * sx)
            y1, y2 = round(y1 * sy), round(y2 * sy)
            label = spec.get("label", "")
            secondary = label.startswith("Go Back") or label == "Exit"
            button = tk.Button(
                canvas, text=label,
                command=lambda x=(x1 + x2) // 2, y=(y1 + y2) // 2:
                    canvas.event_generate("<Button-1>", x=x, y=y),
                bg="#303030" if secondary else BLUE,
                fg=GOLD if secondary else TEXT,
                activebackground="#3a3a3a" if secondary else "#1748d7",
                activeforeground=GOLD if secondary else TEXT,
                relief="flat", bd=0, highlightthickness=1,
                highlightbackground="#4a4a4a" if secondary else BLUE,
                font=("Segoe UI", 10, "bold"), cursor="hand2",
            )
            canvas.create_window((x1 + x2) // 2, (y1 + y2) // 2,
                                 width=x2 - x1, height=y2 - y1, window=button)
            canvas.native_controls.append(button)
        return canvas.art_item

    def _draw_welcome_screen(self) -> None:
        content = self._build_form("Raw Source Text to Relation Parser", "Enter an API key to begin a session.", "Connect provider")
        card = self._form_card(content)
        tk.Label(card, text="API key", bg="#242424", fg=TEXT,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))
        self.key_entry = tk.Entry(
            card,
            show="•",
            relief="flat", bd=0, bg="#303030", fg=TEXT,
            insertbackground=GOLD,
            font=("Segoe UI", 12),
        )
        self.key_entry.pack(fill="x", ipady=12)
        actions = tk.Frame(card, bg="#242424")
        actions.pack(anchor="w", pady=(20, 0))
        self._form_button(actions, "Continue", self._accept_api_key).pack(side="left")
        self._form_button(actions, "Go Back ←", self.root.destroy, secondary=True).pack(side="left", padx=(10, 0))
        self.key_entry.bind("<Return>", lambda _event: self._accept_api_key())
        self.key_entry.focus_set()

    def _welcome_art_click(self, event: tk.Event) -> None:
        if 172 <= event.x <= 407 and 402 <= event.y <= 449:
            self._accept_api_key()
        elif 221 <= event.x <= 346 and 464 <= event.y <= 503:
            self.root.destroy()

    def _accept_api_key(self) -> None:
        key = self.key_entry.get().strip()
        if not key:
            messagebox.showwarning("API key required", "Enter an API key to continue.", parent=self.root)
            self.key_entry.focus_set()
            return

        self.api_key = key
        self._draw_input_screen()

    def _draw_input_screen(self, source: str = "") -> None:
        content = self._build_form("Text-Relation Parser", "Paste the text you want to structure", "Prepare text")
        card = self._form_card(content)
        tk.Label(card, text="SOURCE TEXT", bg="#242424", fg="#a6a6a6",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 10))
        self.source_text = tk.Text(
            card,
            wrap="word",
            relief="flat",
            bd=0,
            bg="#303030",
            fg=TEXT,
            insertbackground=GOLD,
            font=("Segoe UI", 12), padx=14, pady=14,
            height=15,
        )
        self.source_text.pack(fill="both", expand=True)

        self.status_label = tk.Label(
            card,
            text=f"Selected model: {self.model_id}" if self.provider else "",
            bg="#242424", fg="#a6a6a6", anchor="w",
            font=("Segoe UI", 9), wraplength=900,
        )
        self.status_label.pack(fill="x", pady=(14, 0))
        if source:
            self.source_text.insert("1.0", source)
        actions = tk.Frame(content, bg=CANVAS_BACKGROUND)
        actions.pack(anchor="w", pady=(18, 0))
        self.process_button = self._form_button(actions, "PROCESS", self._start_pipeline)
        self.process_button.pack(side="left")
        def go_back() -> None:
            self.source = self.source_text.get("1.0", "end-1c")
            self._draw_main_screen()
        self._form_button(actions, "Go Back ←", go_back, secondary=True).pack(side="left", padx=(10, 0))
        self.processing = False

    def _process_art_click(self, event: tk.Event) -> None:
        if self.processing:
            return
        if 172 <= event.x <= 407 and 438 <= event.y <= 482:
            self._start_pipeline()
        elif 221 <= event.x <= 346 and 491 <= event.y <= 530:
            self.source = self.source_text.get("1.0", "end-1c")
            self._draw_main_screen()

    def _process_art_motion(self, event: tk.Event) -> None:
        if self.processing:
            return
        if 172 <= event.x <= 407 and 438 <= event.y <= 482:
            hover_index = 0
        elif 221 <= event.x <= 346 and 491 <= event.y <= 530:
            hover_index = 1
        else:
            hover_index = -1
        if hover_index == self.process_hover:
            return
        self.process_hover = hover_index
        self.process_button_art["fill"] = "#f6b500" if hover_index == 0 else GOLD
        self.input_back_button_art["fill"] = "#f6b500" if hover_index == 1 else GOLD
        self._set_art(
            self.process_canvas,
            title="Text-Relation Parser",
            subtitle="Paste the text you want to structure",
            title_y=88,
            subtitle_y=145,
            title_size=30,
            buttons=(self.process_button_art, self.input_back_button_art),
        )

    def _draw_main_screen(self) -> None:
        """Show the post-validation landing page from the supplied reference."""
        content = self._build_form("HORRAY!", "API key verified.", "Choose an action")
        card = self._form_card(content)
        tk.Label(card, text="Continue with a document", bg="#242424", fg=TEXT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(0, 7))
        tk.Label(card, text="Paste text directly or load a local text file.", bg="#242424",
                 fg="#a6a6a6", font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 20))
        self._form_button(card, "Talk it out!", self._open_text_entry).pack(anchor="w", fill="x", pady=(0, 10))
        self._form_button(card, "Upload file", self._upload_text_file).pack(anchor="w", fill="x")
        self._form_button(content, "Go Back ←", self._go_back_to_key_screen, secondary=True).pack(anchor="w", pady=(18, 0))

    def _draw_database_choice_screen(self) -> None:
        content = self._build_form("Choose output", "Select where your structured data will be stored", "Choose storage")
        card = self._form_card(content)
        tk.Label(card, text="Storage destination", bg="#242424", fg=TEXT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(0, 16))
        self._form_button(card, "CSV", lambda: self._database_choice_click(SimpleNamespace(x=250, y=310))).pack(fill="x", pady=(0, 10))
        self._form_button(card, "MySQL", lambda: self._database_choice_click(SimpleNamespace(x=250, y=370))).pack(fill="x")

    def _database_choice_click(self, event: tk.Event) -> None:
        if 172 <= event.x <= 407 and 292 <= event.y <= 338:
            self.database_backend = "csv"
            self.mysql_config = None
            self._draw_main_screen()
        elif 172 <= event.x <= 407 and 350 <= event.y <= 397:
            config = self._ask_mysql_connection_options()
            if config is not None:
                self.database_backend = "mysql"
                self.mysql_config = config
                self._draw_main_screen()

    def _ask_mysql_connection_options(self) -> dict[str, Any] | None:
        host = simpledialog.askstring(
            "MySQL connection",
            "MySQL host [localhost]:",
            initialvalue="localhost",
            parent=self.root,
        )
        if host is None:
            return None
        host = host.strip() or "localhost"

        port_text = simpledialog.askstring(
            "MySQL connection",
            "MySQL port [3306]:",
            initialvalue="3306",
            parent=self.root,
        )
        if port_text is None:
            return None
        try:
            port = int(port_text.strip() or "3306")
        except ValueError:
            messagebox.showerror("Invalid MySQL port", "Enter a port from 1 to 65535.", parent=self.root)
            return None
        if not 1 <= port <= 65535:
            messagebox.showerror("Invalid MySQL port", "Enter a port from 1 to 65535.", parent=self.root)
            return None

        username = simpledialog.askstring(
            "MySQL connection",
            "MySQL username:",
            initialvalue="root",
            parent=self.root,
        )
        if username is None:
            return None
        username = username.strip()
        if not username:
            messagebox.showerror("MySQL username required", "Enter a MySQL username.", parent=self.root)
            return None

        password = simpledialog.askstring(
            "MySQL connection",
            "MySQL password:",
            show="*",
            parent=self.root,
        )
        if password is None:
            return None
        if not password:
            messagebox.showerror("MySQL password required", "Enter a MySQL password.", parent=self.root)
            return None
        return {"host": host, "port": port, "user": username, "password": password}

    def _render_landing_art(self) -> int:
        buttons = []
        for index, button in enumerate(self.landing_button_specs):
            rendered = dict(button)
            if self.landing_hover == index:
                rendered["fill"] = "#f6b500"
            buttons.append(rendered)
        return self._set_art(
            self.landing_canvas,
            title="HORRAY!",
            subtitle="API key verified.",
            title_y=121,
            subtitle_y=190,
            title_size=39,
            buttons=tuple(buttons),
        )

    def _landing_button_at(self, x: int, y: int) -> int:
        for index, button in enumerate(self.landing_button_specs):
            x1, y1, x2, y2 = button["bounds"]
            if x1 <= x <= x2 and y1 <= y <= y2:
                return index
        return -1

    def _landing_click(self, event: tk.Event) -> None:
        index = self._landing_button_at(event.x, event.y)
        if index == 0:
            self._open_text_entry()
        elif index == 1:
            self._upload_text_file()
        elif index == 2:
            self._go_back_to_key_screen()

    def _go_back_to_key_screen(self) -> None:
        if self.on_back is not None:
            self.on_back()
        else:
            self._draw_welcome_screen()

    def _landing_motion(self, event: tk.Event) -> None:
        hover_index = self._landing_button_at(event.x, event.y)
        if hover_index == self.landing_hover:
            return
        self.landing_hover = hover_index
        self._render_landing_art()

    def _open_text_entry(self) -> None:
        self._draw_input_screen(source=self.source)

    def _upload_text_file(self) -> None:
        selected_file = filedialog.askopenfilename(
            parent=self.root,
            title="Choose a text file",
            filetypes=(("Plain-text documents", TEXT_DOCUMENT_PATTERNS),),
        )
        if not selected_file:
            return
        if Path(selected_file).suffix.lower() not in TEXT_DOCUMENT_EXTENSIONS:
            messagebox.showerror(
                "Unsupported file",
                "Choose a plain-text documentation file.",
                parent=self.root,
            )
            return
        try:
            source = Path(selected_file).read_text(encoding="utf-8-sig")
            if "\x00" in source:
                raise ValueError("Binary files are not supported.")
        except (OSError, UnicodeError) as error:
            messagebox.showerror(
                "Could not open file",
                f"Choose a readable UTF-8 text file.\n\n{error}",
                parent=self.root,
            )
            return
        except ValueError as error:
            messagebox.showerror("Unsupported file", str(error), parent=self.root)
            return

        self.source = _load_parser_module().sanitize_source_text(source)
        self._draw_input_screen(source=self.source)

    def _start_pipeline(self) -> None:
        if self.processing:
            return
        raw_text = self.source_text.get("1.0", "end-1c")
        parser = _load_parser_module()
        source = parser.sanitize_source_text(raw_text)
        if source != raw_text:
            self.source_text.delete("1.0", "end")
            self.source_text.insert("1.0", source)
        if not source:
            self.status_label.config(text="Enter some text before processing.")
            self.source_text.focus_set()
            return

        self.source = source
        if self.provider:
            self.prepared_payload = parser.prepare_provider_payload(source)
            storage = (
                self._ask_mysql_storage_options(parser)
                if self.database_backend == "mysql"
                else ("", "")
            )
            if storage is None:
                return
            database_name, table_name = storage
            provider_label = _load_provider_module().PROVIDERS[self.provider].label
            confirmed_free = messagebox.askyesno(
                "Confirm free API access",
                f"The sanitized source and prompt will be sent to {provider_label} using "
                f"model {self.model_id}. Continue only if you have verified in the "
                "provider console that this key and model are on a free tier and this "
                "request will not incur charges. Text-Relation Parser cannot verify billing status.",
                parent=self.root,
            )
            if not confirmed_free:
                self.status_label.config(text="No request was sent.")
                return
            if self.database_backend == "mysql" and not messagebox.askyesno(
                "Confirm MySQL save",
                "Rows will be added to the selected MySQL table. Existing rows will not be replaced. Continue?",
                parent=self.root,
            ):
                return

            self.status_label.config(text="Sending payload to the selected provider…")
            self.processing = True
            self._set_process_button_enabled(False)
            threading.Thread(
                target=self._run_provider_pipeline_worker,
                args=(
                    source,
                    self.prepared_payload,
                    database_name,
                    table_name,
                    self.database_backend,
                    self.mysql_config,
                ),
                daemon=True,
            ).start()
            self.root.after(100, self._poll_pipeline_result)
            return

        if not os.environ.get("TEXT_RELATION_PARSER_API_URL"):
            self.status_label.config(text="Set TEXT_RELATION_PARSER_API_URL before processing.")
            return

        self.status_label.config(text="Sending text to the API…")
        self.processing = True
        self._set_process_button_enabled(False)
        threading.Thread(
            target=self._run_pipeline_worker,
            args=(source,),
            daemon=True,
        ).start()
        self.root.after(100, self._poll_pipeline_result)

    def _ask_mysql_storage_options(self, parser: Any) -> tuple[str, str] | None:
        """Collect validated MySQL database and table names."""
        database_name = simpledialog.askstring(
            "MySQL database name",
            "Database name (1-64 letters, numbers, or underscores; start with a letter or underscore):",
            parent=self.root,
        )
        if database_name is None:
            return None
        database_name = database_name.strip()
        try:
            parser.validate_mysql_identifier(database_name, "database name")
        except ValueError as error:
            messagebox.showerror("Invalid database name", str(error), parent=self.root)
            return None

        table_name = simpledialog.askstring(
            "MySQL table name",
            "Table name (1-64 letters, numbers, or underscores; start with a letter or underscore):",
            initialvalue="daily_activity",
            parent=self.root,
        )
        if table_name is None:
            return None
        table_name = table_name.strip()
        try:
            parser.validate_mysql_identifier(table_name, "table name")
        except ValueError as error:
            messagebox.showerror("Invalid table name", str(error), parent=self.root)
            return None
        return database_name, table_name

    def _run_provider_pipeline_worker(
        self,
        source: str,
        payload: str,
        database_name: str,
        table_name: str,
        database_backend: str = "csv",
        mysql_config: dict[str, Any] | None = None,
    ) -> None:
        connection = None
        try:
            parser = _load_parser_module()
            if database_backend == "mysql":
                if mysql_config is None:
                    raise ValueError("MySQL connection settings are missing.")
                connection = parser.connect_mysql(**mysql_config)
            csv_response = _load_provider_module().generate_csv(
                self.provider, self.api_key, self.model_id, payload,
                fallback_models=self.model_options,
            )
            result = parser.save_provider_csv(
                source,
                csv_response,
            )
            if database_backend == "mysql":
                parser.save_records_to_mysql(
                    connection,
                    result["records"],
                    database_name=database_name,
                    table_name=table_name,
                )
                result["database_name"] = database_name
            self._result_queue.put((True, result))
        except Exception as error:
            self._result_queue.put((False, str(error)))
        finally:
            if connection is not None:
                connection.close()

    def _run_pipeline_worker(self, source_text: str) -> None:
        try:
            result = _load_parser_module().run_pipeline(source_text, api_key=self.api_key)
            self._result_queue.put((True, result))
        except Exception as error:
            self._result_queue.put((False, str(error)))

    def _poll_pipeline_result(self) -> None:
        try:
            succeeded, result = self._result_queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll_pipeline_result)
            return

        self.processing = False
        self._set_process_button_enabled(True)
        if not succeeded:
            self.status_label.config(text=f"Could not process text: {result}")
            return

        self.status_label.config(
            text=(
                f"Saved {result['record_count']} row(s) to MySQL table "
                f"{result['database_name']}.{result['table_name']} and "
                f"CSV {Path(result['csv_path']).name}."
                if "database_name" in result
                else f"Saved {result['record_count']} row(s). CSV: {Path(result['csv_path']).name}"
            )
        )
        self._draw_success_screen(Path(result["csv_path"]))

    def _draw_success_screen(self, csv_path: Path) -> None:
        """Show the completed-processing screen and retain its output for preview."""
        self.result_csv_path = csv_path
        content = self._build_form("WELL DONE!", "Shall we see the results?", "Review results")
        card = self._form_card(content)
        tk.Label(card, text=csv_path.name, bg="#242424", fg=TEXT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(0, 5))
        tk.Label(card, text=str(csv_path.parent), bg="#242424", fg="#a6a6a6",
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 20))
        self._form_button(card, "Preview File", self._preview_result_file).pack(fill="x", pady=(0, 10))
        self._form_button(card, "Open File Location", self._open_result_location).pack(fill="x")
        self._form_button(content, "Go Back ←", lambda: self._draw_input_screen(source=self.source),
                          secondary=True).pack(anchor="w", pady=(18, 0))

    def _render_success_art(self, canvas: tk.Canvas) -> int:
        buttons = []
        for index, button in enumerate(self.success_button_specs):
            rendered = dict(button)
            if self.success_hover == index:
                rendered["fill"] = "#f6b500"
            buttons.append(rendered)
        return self._set_art(
            canvas,
            title="WELL DONE!",
            subtitle="Shall we see the results?",
            title_y=157,
            subtitle_y=311,
            title_size=39,
            buttons=tuple(buttons),
        )

    def _success_button_at(self, x: int, y: int) -> int:
        for index, button in enumerate(self.success_button_specs):
            x1, y1, x2, y2 = button["bounds"]
            if x1 <= x <= x2 and y1 <= y <= y2:
                return index
        return -1

    def _success_art_click(self, event: tk.Event) -> None:
        index = self._success_button_at(event.x, event.y)
        if index == 0:
            self._preview_result_file()
        elif index == 1:
            self._open_result_location()
        elif index == 2:
            self._draw_input_screen(source=self.source)

    def _success_art_motion(self, event: tk.Event) -> None:
        hover_index = self._success_button_at(event.x, event.y)
        if hover_index == self.success_hover:
            return
        self.success_hover = hover_index
        self._render_success_art(self.success_canvas)

    def _preview_result_file(self) -> None:
        """Preview rows from the saved CSV file."""
        parser = _load_parser_module()
        try:
            content = self.result_csv_path.read_text(encoding="utf-8-sig")
            records = parser.parse_csv_content(content)
        except (OSError, UnicodeError, csv.Error, ValueError) as error:
            messagebox.showerror(
                "Could not preview file",
                f"The result CSV could not be displayed as a table.\n\n{error}",
                parent=self.root,
            )
            return
        self._draw_preview_table(records)

    def _draw_preview_table(self, records: list[dict[str, str]]) -> None:
        """Render all CSV records in a non-editable, scrollable table stage."""
        for child in self.root.winfo_children():
            child.destroy()

        self.root.geometry(_scale_geometry(self.root, "1280x820"))
        self.root.resizable(True, True)
        self.root.configure(bg=CANVAS_BACKGROUND)

        container = tk.Frame(self.root, bg=CANVAS_BACKGROUND, padx=32, pady=28)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text="RESULT PREVIEW",
            bg=CANVAS_BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 26, "bold"),
        ).pack(anchor="w")
        tk.Label(
            container,
            text=str(self.result_csv_path),
            bg=CANVAS_BACKGROUND,
            fg="#a6a6a6",
            font=("Segoe UI", 11),
            anchor="w",
        ).pack(fill="x", pady=(4, 16))

        sql_panel = tk.Frame(container, bg="#242424", padx=12, pady=10)
        sql_panel.pack(fill="x", pady=(0, 12))
        tk.Label(
            sql_panel,
            text="SQL COMMAND · temporary SQLite copy of this CSV",
            bg="#242424",
            fg=GOLD,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        sql_actions = tk.Frame(sql_panel, bg="#242424")
        sql_actions.pack(side="right", fill="y", padx=(10, 0))
        self._form_button(sql_actions, "Run SQL", self._run_preview_sql).pack(fill="x")
        self._form_button(sql_actions, "Show CSV", self._show_preview_csv, secondary=True).pack(fill="x", pady=(6, 0))
        self.preview_sql_entry = tk.Text(
            sql_panel, height=3, wrap="none", undo=True,
            bg="#303030", fg=TEXT, insertbackground=GOLD,
            relief="flat", font=("Consolas", 11), padx=8, pady=6,
        )
        self.preview_sql_entry.pack(side="left", fill="both", expand=True)
        sql_scroll = ttk.Scrollbar(sql_panel, orient="vertical", command=self.preview_sql_entry.yview)
        sql_scroll.pack(side="left", fill="y")
        self.preview_sql_entry.configure(yscrollcommand=sql_scroll.set)
        self.preview_sql_entry.insert("1.0", "SELECT * FROM results LIMIT 50;")
        self.preview_sql_entry.bind("<Control-Return>", self._run_preview_sql)
        self.preview_status = tk.Label(
            sql_panel,
            text="Run one SQLite statement at a time. Changes affect this temporary copy only.",
            bg="#242424", fg="#a6a6a6", font=("Segoe UI", 10), anchor="w",
        )
        self.preview_status.pack(side="bottom", fill="x", pady=(6, 0))

        self.preview_records = records
        self.preview_headers = list(records[0]) if records else []
        self._create_preview_sql_database(records, self.preview_headers)

        table_frame = tk.Frame(container, bg="#383838", padx=1, pady=1)
        table_frame.pack(fill="both", expand=True)

        headers = self.preview_headers
        columns = tuple(f"column_{index}" for index in range(len(headers)))
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "Preview.Treeview",
            background="#242424",
            foreground=TEXT,
            fieldbackground="#242424",
            rowheight=34,
            font=("Segoe UI", 12),
        )
        style.configure(
            "Preview.Treeview.Heading",
            background="#303030",
            foreground=GOLD,
            font=("Segoe UI", 12, "bold"),
            relief="flat",
        )
        style.map("Preview.Treeview", background=[("selected", BLUE)], foreground=[("selected", TEXT)])

        table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="Preview.Treeview",
            selectmode="browse",
        )
        vertical = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        horizontal = ttk.Scrollbar(table_frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        row_values = [tuple(record[header] for header in headers) for record in records]
        for index, (column, heading) in enumerate(zip(columns, headers)):
            table.heading(column, text=heading, anchor="w")
            table.column(
                column,
                width=self._preview_column_width(heading, row_values, index),
                minwidth=90,
                stretch=False,
                anchor="w",
            )
        for values in row_values:
            table.insert("", "end", values=values)
        self.preview_table = table
        self.preview_wheel_remainder = 0
        table.bind("<MouseWheel>", self._scroll_preview_wheel)

        footer = tk.Frame(container, bg=CANVAS_BACKGROUND)
        footer.pack(fill="x", pady=(14, 0))
        tk.Label(
            footer,
            text=f"{len(records)} row(s) · {len(headers)} column(s) · Read-only",
            bg=CANVAS_BACKGROUND,
            fg="#a6a6a6",
            font=("Segoe UI", 10),
        ).pack(side="left", pady=8)
        self.preview_count_label = footer.winfo_children()[0]
        tk.Button(
            footer,
            text="← Back to Results",
            command=self._draw_success_screen_from_preview,
            bg=BLUE,
            fg=TEXT,
            activebackground="#1b4cdb",
            activeforeground=TEXT,
            relief="flat",
            padx=18,
            pady=9,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        ).pack(side="right")

    def _create_preview_sql_database(self, records: list[dict[str, str]], headers: list[str]) -> None:
        """Create an isolated SQLite copy for preview-screen commands."""
        old_connection = getattr(self, "preview_sql_connection", None)
        if old_connection is not None:
            old_connection.close()
        self.preview_sql_connection = sqlite3.connect(":memory:")
        self.preview_sql_connection.enable_load_extension(False)

        def authorize_preview_sql(action: int, argument_one: str | None,
                                  argument_two: str | None, _database: str | None,
                                  _trigger: str | None) -> int:
            if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_FUNCTION and (argument_two or argument_one or "").lower() == "load_extension":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.preview_sql_connection.set_authorizer(authorize_preview_sql)
        if not headers:
            return
        quoted_headers = ['"' + header.replace('"', '""') + '"' for header in headers]
        definitions = ", ".join(f"{column} TEXT" for column in quoted_headers)
        self.preview_sql_connection.execute(f"CREATE TABLE results ({definitions})")
        placeholders = ", ".join("?" for _ in headers)
        values = [tuple(record.get(header, "") for header in headers) for record in records]
        self.preview_sql_connection.executemany(
            f"INSERT INTO results VALUES ({placeholders})", values
        )
        self.preview_sql_connection.commit()

    def _run_preview_sql(self, _event: Any = None) -> str:
        """Run one SQLite statement against the in-memory preview copy."""
        statement = self.preview_sql_entry.get("1.0", "end-1c").strip()
        if not statement:
            self.preview_status.config(text="Enter a SQL statement first.", fg="#ffb4a2")
            return "break"
        command = statement.lstrip().split(None, 1)[0].rstrip(";").upper()
        allowed_commands = {
            "SELECT", "WITH", "INSERT", "UPDATE", "DELETE", "REPLACE",
            "CREATE", "ALTER", "DROP", "EXPLAIN", "BEGIN", "COMMIT",
            "ROLLBACK", "SAVEPOINT", "RELEASE",
        }
        if command not in allowed_commands:
            self.preview_status.config(
                text="Use a SQLite query or data/schema command. File and connection commands are blocked.",
                fg="#ffb4a2",
            )
            return "break"
        try:
            cursor = self.preview_sql_connection.execute(statement)
            if cursor.description:
                headers = [column[0] for column in cursor.description]
                rows = cursor.fetchall()
                self._display_preview_rows(headers, rows)
                self.preview_count_label.config(
                    text=f"SQL result · {len(rows)} row(s) · {len(headers)} column(s)"
                )
                self.preview_status.config(
                    text="Query complete. The CSV file and any MySQL table are unchanged.",
                    fg="#a6a6a6",
                )
            else:
                self.preview_sql_connection.commit()
                self.preview_status.config(
                    text=f"Command complete · {max(cursor.rowcount, 0)} row(s) affected in the temporary copy only.",
                    fg="#a6a6a6",
                )
                self._show_preview_sql_table()
        except sqlite3.Error as error:
            self.preview_sql_connection.rollback()
            self.preview_status.config(text=f"SQL error: {error}", fg="#ffb4a2")
        return "break"

    def _display_preview_rows(self, headers: list[str], rows: list[tuple[Any, ...]]) -> None:
        columns = tuple(f"sql_column_{index}" for index in range(len(headers)))
        self.preview_table.configure(columns=columns, displaycolumns=columns)
        for item in self.preview_table.get_children():
            self.preview_table.delete(item)
        for index, (column, heading) in enumerate(zip(columns, headers)):
            self.preview_table.heading(column, text=heading, anchor="w")
            self.preview_table.column(
                column,
                width=self._preview_column_width(heading, rows, index),
                minwidth=90,
                stretch=False,
                anchor="w",
            )
        for row in rows:
            self.preview_table.insert("", "end", values=row)

    def _preview_column_width(
        self, heading: str, rows: list[tuple[Any, ...]], index: int
    ) -> int:
        measure = tkfont.Font(self.root, font=("Segoe UI", 12)).measure
        widest = measure(str(heading))
        for row in rows[:200]:
            if index < len(row):
                widest = max(widest, measure(str(row[index])))
        return min(max(widest + 42, 130), 520)

    def _scroll_preview_wheel(self, event: Any) -> str:
        self.preview_wheel_remainder += event.delta
        row_steps = int(self.preview_wheel_remainder / 120)
        if row_steps:
            self.preview_table.yview_scroll(-row_steps, "units")
            self.preview_wheel_remainder -= row_steps * 120
        return "break"

    def _show_preview_sql_table(self) -> None:
        try:
            cursor = self.preview_sql_connection.execute("SELECT * FROM results")
            headers = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
        except sqlite3.Error:
            headers, rows = [], []
        self._display_preview_rows(headers, rows)
        self.preview_count_label.config(
            text=f"Temporary results table · {len(rows)} row(s) · {len(headers)} column(s)"
        )

    def _show_preview_csv(self) -> None:
        """Reset the table view and SQL database from the saved CSV."""
        self._create_preview_sql_database(self.preview_records, self.preview_headers)
        self._display_preview_rows(
            self.preview_headers,
            [tuple(record.get(header, "") for header in self.preview_headers)
             for record in self.preview_records],
        )
        self.preview_count_label.config(
            text=f"{len(self.preview_records)} row(s) · {len(self.preview_headers)} column(s) · CSV read-only"
        )
        self.preview_status.config(
            text="Preview reset from the saved CSV. SQL changes were temporary.",
            fg="#a6a6a6",
        )

    def _draw_success_screen_from_preview(self) -> None:
        """Return from stage six to the existing results screen."""
        self.root.resizable(True, True)
        self._draw_success_screen(self.result_csv_path)

    def _open_result_location(self) -> None:
        """Open the directory containing the saved CSV file."""
        try:
            database_directory = self.result_csv_path.parent
            if not database_directory.is_dir():
                raise FileNotFoundError(f"CSV directory not found: {database_directory}")
            if sys.platform == "win32":
                os.startfile(database_directory)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(database_directory)])
            else:
                subprocess.Popen(["xdg-open", str(database_directory)])
        except OSError as error:
            messagebox.showerror(
                "Could not open file location",
                f"The database directory could not be opened.\n\n{error}",
                parent=self.root,
            )

    def _set_process_button_enabled(self, enabled: bool) -> None:
        """Prevent duplicate submissions while the background request runs."""
        self.process_button.configure(state="normal" if enabled else "disabled")


def launch(provider: str = "", api_key: str = "", model_id: str = "") -> None:
    """Open the application, optionally with a validated provider session."""
    root = DpiTk()
    TextRelationParserApp(root, provider=provider, api_key=api_key, model_id=model_id)
    root.mainloop()


if __name__ == "__main__":
    launch()
