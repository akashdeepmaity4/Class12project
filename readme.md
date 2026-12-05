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
pip install -r requirements.txt
python run.py
```

MySQL output requires a reachable MySQL server and valid connection credentials. CSV files are written to `temp-csv/`.
