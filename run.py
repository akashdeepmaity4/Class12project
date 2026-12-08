from __future__ import annotations

import importlib.util
import queue
import sys
import threading
import tkinter as tk
from tkinter_unblur import Tk as DpiTk
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
PROVIDER_MODULE_PATH = ROOT / "python-scripts" / "providers.py"
UI_MODULE_PATH = ROOT / "python-scripts" / "UI.py"
GRAPHICS_MODULE_PATH = ROOT / "python-scripts" / "ui_graphics.py"
GOLD = "#fffdde"
INK = "#242424"
PANEL = "#1b1b1b"
BACKGROUND = "#121212"
BLUE = "#275bef"
TEXT = "#ededed"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 780
BASE_WIDTH = 520
BASE_HEIGHT = 555


def _scale_geometry(root: tk.Tk, geometry: str) -> str:
	return root.scale_geometry(geometry) if hasattr(root, "scale_geometry") else geometry


def _scale_value(root: tk.Tk, value: int) -> int:
	return root.scale_value(value) if hasattr(root, "scale_value") else value
PROVIDER_OPTIONS = (
	("Google Gemini", "gemini"),
	("OpenAI", "openai"),
	("xAI", "xai"),
	("Anthropic Claude", "anthropic"),
	("Groq-hosted Llama", "groq"),
)

#attention: key-value pairs
LOCAL_KEY_TRIGGER = "passwordlocal"
LOCAL_KEY_TRIGGER_ALTERNATIVE = "passwordlocal2"
LOCAL_KEY_PROVIDER = "Google Gemini"
LOCAL_KEY_PROVIDER_ALTERNATIVE = "Google Gemini (alternative)"

try:
	from local_config import LOCAL_API_KEYS
except ImportError:
	LOCAL_API_KEYS: dict[str, str] = {}


def _load_module(module_name: str, module_path: Path) -> Any:
	spec = importlib.util.spec_from_file_location(module_name, module_path)
	if spec is None or spec.loader is None:
		raise ImportError(f"Could not load module from {module_path}")
	module = importlib.util.module_from_spec(spec)
	sys.modules[module_name] = module
	spec.loader.exec_module(module)
	return module


def _draw_screen_art(
	canvas: tk.Canvas,
	*,
	title: str,
	subtitle: str,
	buttons: tuple[dict[str, Any], ...] = (),
	title_y: int = 113,
	subtitle_y: int = 181,
	title_size: int = 35,
) -> int:
	graphics = _load_module("text_relation_parser_ui_graphics", GRAPHICS_MODULE_PATH)
	image = graphics.render_screen(
		WINDOW_WIDTH, WINDOW_HEIGHT, title=title, subtitle=subtitle, buttons=(),
		title_y=round(title_y * WINDOW_HEIGHT / BASE_HEIGHT),
		subtitle_y=round(subtitle_y * WINDOW_HEIGHT / BASE_HEIGHT), title_size=round(title_size * 1.35),
	)
	canvas.art_image = image
	art_id = canvas.create_image(0, 0, image=image, anchor="nw")
	canvas.native_controls = []
	for spec in buttons:
		x1, y1, x2, y2 = spec["bounds"]
		x1, x2 = round(x1 * WINDOW_WIDTH / BASE_WIDTH), round(x2 * WINDOW_WIDTH / BASE_WIDTH)
		y1, y2 = round(y1 * WINDOW_HEIGHT / BASE_HEIGHT), round(y2 * WINDOW_HEIGHT / BASE_HEIGHT)
		label = spec.get("label", "")
		secondary = label.startswith("Go Back") or label == "Exit"
		button = tk.Button(
			canvas, text=label,
			command=lambda x=(x1+x2)//2, y=(y1+y2)//2: canvas.event_generate("<Button-1>", x=x, y=y),
			bg="#303030" if secondary else BLUE, fg=GOLD if secondary else TEXT,
			activebackground="#3a3a3a" if secondary else "#1748d7",
			activeforeground=GOLD if secondary else TEXT,
			relief="flat", bd=0, highlightthickness=1,
			highlightbackground="#4a4a4a" if secondary else BLUE,
			font=("Segoe UI", 11, "bold"), cursor="hand2",
		)
		canvas.create_window((x1+x2)//2, (y1+y2)//2, width=x2-x1, height=y2-y1, window=button)
		canvas.native_controls.append(button)
	return art_id


def _place_canvas(canvas: tk.Canvas, x: int, y: int, width: int, height: int, window: tk.Widget) -> None:
	sx, sy = WINDOW_WIDTH / BASE_WIDTH, WINDOW_HEIGHT / BASE_HEIGHT
	canvas.create_window(round(x*sx), round(y*sy), width=round(width*sx), height=round(height*sy), window=window)


def _bind_canvas(canvas: tk.Canvas, sequence: str, handler: Any) -> None:
	def dispatch(event: tk.Event) -> None:
		event.x = round(event.x * BASE_WIDTH / WINDOW_WIDTH)
		event.y = round(event.y * BASE_HEIGHT / WINDOW_HEIGHT)
		handler(event)
	canvas.bind(sequence, dispatch)


class WelcomeFlow:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("Text-Relation Parser")
		self.root.geometry(_scale_geometry(self.root, "1280x820"))
		self.root.minsize(_scale_value(self.root, 960), _scale_value(self.root, 680))
		self.root.resizable(True, True)
		self.root.configure(bg=BACKGROUND)
		self.provider = ""
		self.api_key = ""
		self._results: queue.Queue[tuple[bool, Any]] = queue.Queue()
		self._draw_welcome_screen()

	def _page(self, title: str, subtitle: str, step: str) -> tk.Frame:
		for child in self.root.winfo_children():
			child.destroy()
		shell = tk.Frame(self.root, bg=BACKGROUND)
		shell.pack(fill="both", expand=True)
		rail = tk.Frame(shell, bg="#181818", width=235, padx=26, pady=30,
		                 highlightthickness=1, highlightbackground="#303030")
		rail.pack(side="left", fill="y")
		rail.pack_propagate(False)
		tk.Label(rail, text="WORKFLOW", bg="#181818", fg="#888888",
		         font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(8, 10))
		tk.Label(rail, text=step, bg="#242424", fg=GOLD,
		         anchor="w", padx=11, pady=11, font=("Segoe UI", 10, "bold")).pack(fill="x")
		tk.Frame(rail, height=1, bg="#383838").pack(fill="x", pady=24)
		tk.Label(rail, text="PRIVATE WORKSPACE", bg="#181818", fg="#a6a6a6",
		         font=("Segoe UI", 9, "bold")).pack(anchor="w")
		main = tk.Frame(shell, bg=BACKGROUND, padx=38, pady=30)
		main.pack(side="left", fill="both", expand=True)
		header = tk.Frame(main, bg=INK, padx=28, pady=22,
		                  highlightthickness=1, highlightbackground="#383838")
		header.pack(fill="x", pady=(0, 24))
		tk.Label(header, text=title, bg=INK, fg=TEXT,
		         font=("Segoe UI", 24, "bold")).pack(anchor="w")
		tk.Label(header, text=subtitle, bg=INK, fg="#a6a6a6",
		         font=("Segoe UI", 11)).pack(anchor="w", pady=(5, 0))
		content = tk.Frame(main, bg=BACKGROUND)
		content.pack(fill="both", expand=True)
		return content

	def _button(self, parent: tk.Widget, label: str, command: Any, secondary: bool = False) -> tk.Button:
		return tk.Button(parent, text=label, command=command,
		                 bg="#303030" if secondary else BLUE,
		                 fg=GOLD if secondary else TEXT,
		                 activebackground="#404040" if secondary else "#1b4cdb",
		                 activeforeground=GOLD if secondary else TEXT,
		                 relief="flat", bd=0, padx=22, pady=12,
		                 font=("Segoe UI", 10, "bold"), cursor="hand2")

	def _draw_welcome_screen(self) -> None:
		content = self._page("Raw Source Text to Relation Parser", "Choose an API provider to continue", "Connect provider")
		card = tk.Frame(content, bg=INK, padx=28, pady=26,
		                highlightthickness=1, highlightbackground="#383838")
		card.pack(fill="x", anchor="nw")
		tk.Label(card, text="API PROVIDER", bg=INK, fg=TEXT,
		         font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))
		selected_label = next(
			(label for label, provider_id in PROVIDER_OPTIONS if provider_id == self.provider),
			PROVIDER_OPTIONS[0][0],
		)
		self.provider_var = tk.StringVar(value=selected_label)
		self.provider_menu = tk.OptionMenu(
			card,
			self.provider_var,
			*(label for label, _provider_id in PROVIDER_OPTIONS),
		)
		self.provider_menu.config(
			bg="#303030", fg=TEXT, activebackground="#404040", activeforeground=GOLD,
			bd=0, highlightthickness=0, anchor="center", font=("Segoe UI", 12),
		)
		self.provider_menu["menu"].config(bg="#303030", fg=TEXT, activebackground=BLUE, activeforeground=TEXT)
		self.provider_menu.pack(fill="x", ipady=8)
		actions = tk.Frame(card, bg=INK)
		actions.pack(anchor="w", pady=(20, 0))
		self._button(actions, "Continue", self._select_provider).pack(side="left")
		self._button(actions, "Exit", self.root.destroy, secondary=True).pack(side="left", padx=(10, 0))
		self.provider_menu.bind("<Return>", lambda _event: self._select_provider())

	def _welcome_art_click(self, event: tk.Event) -> None:
		if 145 <= event.x <= 362 and 402 <= event.y <= 445:
			self._select_provider()
		elif 203 <= event.x <= 317 and 462 <= event.y <= 502:
			self.root.destroy()

	def _welcome_art_motion(self, event: tk.Event) -> None:
		if 145 <= event.x <= 362 and 402 <= event.y <= 445:
			hover_index = 0
		elif 203 <= event.x <= 317 and 462 <= event.y <= 502:
			hover_index = 1
		else:
			hover_index = -1
		if hover_index == self.welcome_hover:
			return
		self.welcome_hover = hover_index
		image = _load_module("text_relation_parser_ui_graphics", GRAPHICS_MODULE_PATH).render_screen(
			WINDOW_WIDTH, WINDOW_HEIGHT,
			title="WELCOME!",
			subtitle="Choose an API provider to continue",
			buttons=(),
			title_y=113, subtitle_y=181, title_size=35,
		)
		self.welcome_canvas.art_image = image
		self.welcome_canvas.itemconfigure(self.welcome_art_id, image=image)

	def _select_provider(self) -> None:
		label = self.provider_var.get()
		self.provider = next(
			(provider_id for option_label, provider_id in PROVIDER_OPTIONS if option_label == label),
			"",
		)
		if not self.provider:
			return
		self._draw_key_screen(label)

	def _draw_key_screen(self, provider_label: str, api_key: str = "") -> None:
		content = self._page("API key", f"Enter your {provider_label} key to continue", "Verify access")
		card = tk.Frame(content, bg=INK, padx=28, pady=26,
		                highlightthickness=1, highlightbackground="#383838")
		card.pack(fill="x", anchor="nw")
		tk.Label(card, text="API KEY", bg=INK, fg=TEXT,
		         font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))
		self.key_entry = tk.Entry(
			card, show="•", relief="flat", bd=0, bg="#303030",
			fg=TEXT, insertbackground=GOLD, font=("Segoe UI", 12),
		)
		self.key_entry.pack(fill="x", ipady=12)
		if api_key:
			self.key_entry.insert(0, api_key)
		self.status_label = tk.Label(
			card, text="One non-generative model-list request will verify the key.",
			bg=INK, fg="#a6a6a6", font=("Segoe UI", 9), wraplength=850, anchor="w",
		)
		self.status_label.pack(fill="x", pady=(14, 0))
		actions = tk.Frame(card, bg=INK)
		actions.pack(anchor="w", pady=(20, 0))
		self._button(actions, "Continue", self._validate_key).pack(side="left")
		self._button(actions, "Go Back ←", self._draw_welcome_screen, secondary=True).pack(side="left", padx=(10, 0))
		self.key_entry.bind("<Return>", lambda _event: self._validate_key())
		self.key_entry.focus_set()
		self.validation_button = actions.winfo_children()[0]
		self.validating = False

	def _key_art_click(self, event: tk.Event) -> None:
		if 145 <= event.x <= 362 and 415 <= event.y <= 458:
			self._validate_key()
		elif 203 <= event.x <= 317 and 468 <= event.y <= 507:
			self._draw_welcome_screen()

	def _validate_key(self) -> None:
		if self.validating:
			return
		api_key = self.key_entry.get().strip()
		if not api_key:
			self.status_label.config(text="Enter an API key to continue.")
			self.key_entry.focus_set()
			return
		if self.provider == "gemini" and api_key in (
			LOCAL_KEY_TRIGGER, LOCAL_KEY_TRIGGER_ALTERNATIVE
		):
			key_name = (
				LOCAL_KEY_PROVIDER_ALTERNATIVE
				if api_key == LOCAL_KEY_TRIGGER_ALTERNATIVE
				else LOCAL_KEY_PROVIDER
			)
			api_key = LOCAL_API_KEYS.get(key_name, "").strip()
			if not api_key or api_key == "YOUR_ACTUAL_API_KEY_HERE":
				self.status_label.config(
					text=f"Set {key_name}'s key in local_config.py to use the local shortcut."
				)
				self.key_entry.focus_set()
				return

		self.validating = True
		self.validation_button.configure(state="disabled")
		self.status_label.config(text="Checking the key… no prompt or source text is sent.")
		threading.Thread(
			target=self._validate_worker, args=(self.provider, api_key), daemon=True
		).start()
		self.root.after(100, self._poll_validation)

	def _validate_worker(self, provider: str, api_key: str) -> None:
		try:
			providers = _load_module("text_relation_parser_providers", PROVIDER_MODULE_PATH)
			validation = providers.validate_api_key(
				provider, api_key, include_model=True, include_models=(provider == "gemini")
			)
			self._results.put((True, (provider, api_key, *validation)))
		except Exception as error:
			self._results.put((False, str(error)))

	def _poll_validation(self) -> None:
		try:
			succeeded, result = self._results.get_nowait()
		except queue.Empty:
			self.root.after(100, self._poll_validation)
			return

		self.validating = False
		self.validation_button.configure(state="normal")
		if not succeeded:
			self.status_label.config(text=result)
			return

		provider, api_key, model_count, model_id, *extra = result
		if provider == "gemini" and extra:
			self._draw_model_choice_screen(api_key, model_count, model_id, extra[0])
			return
		self.status_label.config(
			text=f"Key verified. {model_count} model(s) available; selected {model_id}."
		)
		self.root.after(250, lambda: self._open_ui(provider, api_key, model_id))

	def _draw_model_choice_screen(
		self, api_key: str, model_count: int, default_model: str, model_options: list[str]
	) -> None:
		content = self._page(
			"Choose a Gemini model",
		"Free-tier text models only. On retryable errors, the app tries up to three models in sequence.",
			"Select model",
		)
		card = tk.Frame(content, bg=INK, padx=28, pady=26,
		                highlightthickness=1, highlightbackground="#383838")
		card.pack(fill="x", anchor="nw")
		tk.Label(card, text=f"{len(model_options)} text model(s) available ({model_count} total).",
		         bg=INK, fg="#a6a6a6", font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 12))
		self.model_choice = tk.StringVar(value=default_model)
		model_menu = tk.OptionMenu(card, self.model_choice, *model_options)
		model_menu.config(bg="#303030", fg=TEXT, activebackground="#404040",
		                  activeforeground=GOLD, bd=0, highlightthickness=0,
		                  anchor="center", font=("Segoe UI", 12))
		model_menu["menu"].config(bg="#303030", fg=TEXT, activebackground=BLUE,
		                          activeforeground=TEXT)
		model_menu.pack(fill="x", ipady=8)
		actions = tk.Frame(card, bg=INK)
		actions.pack(anchor="w", pady=(20, 0))
		self._button(
			actions, "Continue",
			lambda: self._open_ui("gemini", api_key, self.model_choice.get(), model_options),
		).pack(side="left")
		self._button(
			actions, "Go Back ←",
			lambda: self._draw_key_screen("Google Gemini", api_key=api_key),
			secondary=True,
		).pack(side="left", padx=(10, 0))

	def _open_ui(
		self, provider: str, api_key: str, model_id: str,
		model_options: list[str] | None = None,
	) -> None:
		self.api_key = api_key
		ui_module = _load_module("text_relation_parser_main_ui", UI_MODULE_PATH)
		self.ui_app = ui_module.TextRelationParserApp(
			self.root,
			provider=provider,
			api_key=api_key,
			model_id=model_id,
			model_options=model_options,
			on_back=self._return_to_key_screen,
		)

	def _return_to_key_screen(self) -> None:
		provider_label = next(
			(label for label, provider_id in PROVIDER_OPTIONS if provider_id == self.provider),
			"API provider",
		)
		self._draw_key_screen(provider_label, api_key=self.api_key)


def main() -> None:
	root = DpiTk()
	WelcomeFlow(root)
	root.mainloop()


if __name__ == "__main__":
	main()
