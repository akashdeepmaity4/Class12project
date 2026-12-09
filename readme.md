# Text-Relation Parser

A Python desktop app that converts source text into CSV. Choose a provider, enter its API key, paste or open a document, and process it. Save each result as a CSV file; optionally also append its rows to a MySQL table. The preview reads the saved CSV.

## Providers

- Google Gemini
- OpenAI
- xAI
- Anthropic Claude
- Groq-hosted Llama

## Run

```powershell
python run.py
```

`Pillow` and `tkinter-unblur` are bundled in `vendor/`, so the UI runs offline with no install step and the folder can be moved anywhere. `tkinter` ships with Python, and `mysql-connector-python` is expected to be installed already (it is only needed for MySQL output). To install everything normally instead, run `pip install -r requirements.txt`.


MySQL output requires a reachable MySQL server and valid connection credentials. CSV files are written to `temp-csv/`.

## In case of cloning from GitHub

- Copy `local_config.example.py` to `local_config.py` in the project root.
- Fill it with your keys (`local_config.py` is git-ignored, so it is never committed):

```python
LOCAL_API_KEYS = {
    "Google Gemini": "paste-your-real-key-here",
    "Google Gemini (alternative)": "paste-a-second-key-here",
}
```

- The demo shortcut is `passwordlocal` (and `passwordlocal2` for the alternative key).
