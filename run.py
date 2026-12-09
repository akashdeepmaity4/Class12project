from __future__ import annotations
import importlib.util
import queue
import sys
import sysconfig
import threading
import tkinter as tk
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parent


def _vendor_is_compatible() -> bool:
	"""Only use bundled binaries built for this interpreter and platform."""
	binaries = list((ROOT / "vendor").rglob("*.pyd"))
	if not binaries:
		return True
	tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
	platform = sysconfig.get_platform().replace("-", "_").replace(".", "_")
	suffix = f".{tag}-{platform}.pyd"
	return all(binary.name.endswith(suffix) for binary in binaries)


# Use the packages bundled next to this file so the app runs without pip installs.
_VENDOR = ROOT / "vendor"
if _VENDOR.is_dir() and _vendor_is_compatible():
	sys.path.insert(0, str(_VENDOR))
from tkinter_unblur import Tk as DpiTk
PROVIDER_MODULE_PATH = ROOT / "python-scripts" / "providers.py"
UI_MODULE_PATH = ROOT / "python-scripts" / "UI.py"
GRAPHICS_MODULE_PATH = ROOT / "python-scripts" / "ui_graphics.py"
GOLD = "#e3a004"
INK = "#eeeeee"
BACKGROUND = "#eef0f4"
TEXT = "#333333"
def _scale_geometry(root: tk.Tk, geometry: str) -> str:
	return root.scale_geometry(geometry) if hasattr(root, "scale_geometry") else geometry

def _center_window(root: tk.Tk) -> None:
	root.update_idletasks()
	width, height = root.winfo_width(), root.winfo_height()
	root.geometry(f"+{(root.winfo_screenwidth() - width) // 2}+{(root.winfo_screenheight() - height) // 2}")

def _widget_exists(widget: tk.Widget | None) -> bool:
	"""True while a widget has not been destroyed by a screen change."""
	try:
		return widget is not None and bool(widget.winfo_exists())
	except tk.TclError:
		return False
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
class WelcomeFlow:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("Text-Relation Parser")
		self.root.geometry(_scale_geometry(self.root, "520x555"))
		self.root.resizable(False, False)
		self.root.configure(bg=BACKGROUND)
		self.provider = ""
		self.api_key = ""
		self._results: queue.Queue[tuple[bool, Any]] = queue.Queue()
		self._draw_welcome_screen()

	def _page(self, title: str, subtitle: str) -> tk.Frame:
		for child in self.root.winfo_children():
			child.destroy()
		self.root.geometry(_scale_geometry(self.root, "520x555"))
		self.root.resizable(False, False)
		width, height = (self.root.scale_value(n) if hasattr(self.root, "scale_value") else n for n in (520, 555)); sx, sy = width / 520, height / 555
		canvas = tk.Canvas(self.root, width=width, height=height, bg=BACKGROUND, highlightthickness=0)
		canvas.pack(fill="both", expand=True)
		title_size = 19 if len(title) >= 30 else 26 if len(title) < 19 else 23
		image = _load_module('text_relation_parser_ui_graphics', GRAPHICS_MODULE_PATH).render_screen(width, height, title=title, subtitle=subtitle, title_size=round(title_size * sx), subtitle_size=round(12 * sx))
		canvas.art_image = image
		canvas.create_image(0, 0, image=image, anchor="nw")
		content = tk.Frame(canvas, bg=INK, padx=4, pady=4)
		canvas.create_window(width // 2, round(350 * sy), width=round(405 * sx), height=round(350 * sy), window=content)
		_center_window(self.root)
		return content
	def _button(self, parent: tk.Widget, label: str, command: Any, secondary: bool = False) -> tk.Button:
		return tk.Button(parent, text=label, command=command,
			bg="#dddddd" if secondary else GOLD, fg=TEXT if secondary else INK,
			activebackground="#cccccc" if secondary else "#f6b500", activeforeground=TEXT if secondary else INK,
			relief="flat", bd=0, padx=22, pady=12, font=("Segoe UI", 10, "bold"), cursor="hand2")

	def _draw_welcome_screen(self) -> None:
		content = self._page("Raw Source Text to Relation Parser", "Choose an API provider to continue")
		card = tk.Frame(content, bg=INK, padx=24, pady=20)
		card.pack(fill="both", expand=True)
		tk.Label(card, text='API PROVIDER', bg=INK, fg=TEXT, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(0, 8))
		selected_label = next((label for label, provider_id in PROVIDER_OPTIONS if provider_id == self.provider), PROVIDER_OPTIONS[0][0])
		self.provider_var = tk.StringVar(value=selected_label)
		self.provider_menu = tk.OptionMenu(card, self.provider_var, *(label for label, _provider_id in PROVIDER_OPTIONS))
		self.provider_menu.config(
			bg=INK, fg=TEXT, activebackground="#dddddd", activeforeground=TEXT,
			bd=0, highlightthickness=0, anchor="center", font=("Segoe UI", 12),
		)
		self.provider_menu["menu"].config(bg=INK, fg=TEXT, activebackground=GOLD, activeforeground=INK)
		self.provider_menu.pack(fill="x", ipady=8)
		actions = tk.Frame(card, bg=INK)
		actions.pack(side="bottom", fill="x", pady=(20, 0))
		self._button(actions, "Continue", self._select_provider).pack(fill="x")
		self._button(actions, "Exit", self.root.destroy, secondary=True).pack(fill="x", pady=(8, 0))
		self.provider_menu.bind("<Return>", lambda _event: self._select_provider())
	def _select_provider(self) -> None:
		label = self.provider_var.get()
		self.provider = next((provider_id for option_label, provider_id in PROVIDER_OPTIONS if option_label == label), '')
		if not self.provider:
			return
		self._draw_key_screen(label)

	def _draw_key_screen(self, provider_label: str, api_key: str = "") -> None:
		content = self._page("API key", f"Enter your {provider_label} key to continue")
		card = tk.Frame(content, bg=INK, padx=24, pady=20)
		card.pack(fill="both", expand=True)
		tk.Label(card, text='API KEY', bg=INK, fg=TEXT, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(0, 8))
		self.key_entry = tk.Entry(
			card, show="•", relief="solid", bd=2, bg="#dddddd",
			fg=TEXT, insertbackground=TEXT, font=("Segoe UI", 12),
		)
		self.key_entry.pack(fill="x", ipady=12)
		if api_key:
			self.key_entry.insert(0, api_key)
		self.status_label = tk.Label(card, text='One non-generative model-list request will verify the key.', bg=INK, fg=TEXT, font=('Segoe UI', 9), wraplength=340, anchor='w')
		self.status_label.pack(fill="x", pady=(14, 0))
		actions = tk.Frame(card, bg=INK)
		actions.pack(side="bottom", fill="x", pady=(20, 0))
		self._button(actions, "Continue", self._validate_key).pack(fill="x")
		self._button(actions, "Go Back ←", self._draw_welcome_screen, secondary=True).pack(fill="x", pady=(8, 0))
		self.key_entry.bind("<Return>", lambda _event: self._validate_key())
		self.key_entry.focus_set()
		self.validation_button = actions.winfo_children()[0]
		self.validating = False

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
				self.status_label.config(text=f"Set {key_name}'s key in local_config.py to use the local shortcut.")
				self.key_entry.focus_set()
				return
		self.validating = True
		self.validation_button.configure(state="disabled")
		self.status_label.config(text="Checking the key… no prompt or source text is sent.")
		threading.Thread(target=self._validate_worker, args=(self.provider, api_key), daemon=True).start()
		self.root.after(100, self._poll_validation)
	def _validate_worker(self, provider: str, api_key: str) -> None:
		try:
			providers = _load_module("text_relation_parser_providers", PROVIDER_MODULE_PATH)
			validation = providers.validate_api_key(provider, api_key, include_model=True, include_models=provider == 'gemini')
			self._results.put((True, (provider, api_key, *validation)))
		except Exception as error:
			self._results.put((False, str(error)))

	def _poll_validation(self) -> None:
		try:
			succeeded, result = self._results.get_nowait()
		except queue.Empty:
			if _widget_exists(getattr(self, "validation_button", None)):
				self.root.after(100, self._poll_validation)
			return
		self.validating = False
		if not (
			_widget_exists(getattr(self, "validation_button", None))
			and _widget_exists(getattr(self, "status_label", None))
		):
			return
		self.validation_button.configure(state="normal")
		if not succeeded:
			self.status_label.config(text=result)
			return
		provider, api_key, model_count, model_id, *extra = result
		if provider == "gemini" and extra:
			self._draw_model_choice_screen(api_key, model_count, model_id, extra[0])
			return
		self.status_label.config(text=f'Key verified. {model_count} model(s) available; selected {model_id}.')
		self.root.after(250, lambda: self._open_ui(provider, api_key, model_id))

	def _draw_model_choice_screen(
		self, api_key: str, model_count: int, default_model: str, model_options: list[str]
	) -> None:
		content = self._page('Choose a Gemini model', 'Free-tier text models only. On retryable errors, the app tries up to three models in sequence.')
		card = tk.Frame(content, bg=INK, padx=24, pady=20)
		card.pack(fill="both", expand=True)
		tk.Label(card, text=f'{len(model_options)} text model(s) available ({model_count} total).', bg=INK, fg=TEXT, font=('Segoe UI', 10)).pack(anchor='w', pady=(0, 12))
		self.model_choice = tk.StringVar(value=default_model)
		model_menu = tk.OptionMenu(card, self.model_choice, *model_options)
		model_menu.config(bg=INK, fg=TEXT, activebackground="#dddddd",
		                  activeforeground=TEXT, bd=0, highlightthickness=0,
		                  anchor="center", font=("Segoe UI", 12))
		model_menu["menu"].config(bg=INK, fg=TEXT, activebackground=GOLD,
		                          activeforeground=INK)
		model_menu.pack(fill="x", ipady=8)
		actions = tk.Frame(card, bg=INK)
		actions.pack(side="bottom", fill="x", pady=(20, 0))
		self._button(actions, 'Continue', lambda: self._open_ui('gemini', api_key, self.model_choice.get(), model_options)).pack(fill="x")
		self._button(actions, 'Go Back ←', lambda: self._draw_key_screen('Google Gemini', api_key=api_key), secondary=True).pack(fill="x", pady=(8, 0))

	def _open_ui(
		self, provider: str, api_key: str, model_id: str,
		model_options: list[str] | None = None,
	) -> None:
		self.api_key = api_key
		ui_module = _load_module("text_relation_parser_main_ui", UI_MODULE_PATH)
		self.ui_app = ui_module.TextRelationParserApp(self.root, provider=provider, api_key=api_key, model_id=model_id, model_options=model_options, on_back=self._return_to_key_screen)
	def _return_to_key_screen(self) -> None:
		provider_label = next((label for label, provider_id in PROVIDER_OPTIONS if provider_id == self.provider), 'API provider')
		self._draw_key_screen(provider_label, api_key=self.api_key)
def main() -> None:
	root = DpiTk()
	WelcomeFlow(root)
	root.mainloop()
if __name__ == "__main__":
	main()
