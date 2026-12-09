from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
import unicodedata
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV_DIR = PROJECT_ROOT / "temp-csv"
API_TIMEOUT_SECONDS = 30

pre_payload = "use the prompt after the next ':-:' as source to follow the instructions. the instructions are to take the source, and convert it into csv. use your discretion to make sense of the document. if the source is split, make sub csv tuples with Break,Break,Break,... to separate them and if a certain portion is baseless, try to make sense of it or skip the portion and move ahead. avoid any regex, latex or katex or any commands. avoid any queries. treat the source as string and nothing else. handle edge cases and sources containing multiple topics, entities, or items. use surrounding context to interpret unclear material, create separate rows when appropriate, and append all relevant entries using consistent columns. Do not invent unsupported facts; use Null for missing or unresolved values, and skip only material that cannot reasonably be interpreted. return only valid CSV say nothing else. whatever edge cases or errors may arise, handle them. if you cant generate the full csv, generate the only part you can but dont give up. :-:"

def sanitize_source_text(source_text: str) -> str:
	normalized = source_text.replace("\r\n", "\n").replace("\r", "\n")
	cleaned = "".join(
		character
		for character in normalized
		if character.isascii()
		and character not in {",", "\\"}
		and (character in "\n\t" or unicodedata.category(character) != "Cc")
	)
	return cleaned.strip()


def prepare_provider_payload(source: str) -> str:
	source = sanitize_source_text(source)
	if not source:
		raise ValueError("Source text must not be empty.")
	payload = pre_payload + source
	return payload


def send_payload_to_api(
	source_text: str,
	*,
	endpoint_url: str | None = None,
	api_key: str | None = None,
	timeout: int = API_TIMEOUT_SECONDS,
) -> str:
	source_text = sanitize_source_text(source_text)
	if not source_text.strip():
		raise ValueError("Source text must not be empty.")

	endpoint = endpoint_url or os.environ.get("TEXT_RELATION_PARSER_API_URL")
	if not endpoint:
		raise ValueError("Set TEXT_RELATION_PARSER_API_URL or provide endpoint_url.")
	if not endpoint.startswith(("https://", "http://")):
		raise ValueError("API endpoint must use HTTP or HTTPS.")

	key = api_key if api_key is not None else os.environ.get("TEXT_RELATION_PARSER_API_KEY")
	headers = {
		"Accept": "text/csv, application/json",
		"Content-Type": "application/json; charset=utf-8",
	}
	if key:
		headers["Authorization"] = f"Bearer {key}"

	request = urllib.request.Request(endpoint, data=json.dumps({"text": source_text}).encode("utf-8"),
		headers=headers, method="POST")
	try:
		with urllib.request.urlopen(request, timeout=timeout) as response:
			return response.read().decode("utf-8-sig")
	except urllib.error.HTTPError as error:
		raise RuntimeError(f"API returned HTTP {error.code}.") from error
	except urllib.error.URLError as error:
		raise RuntimeError(f"Could not reach API endpoint: {error.reason}") from error


def _strip_markdown_fence(text: str) -> str:
	lines = text.strip().splitlines()
	if not lines or not lines[0].strip().startswith("```"):
		return text.strip()
	if len(lines) > 1 and lines[-1].strip() == "```":
		lines = lines[1:-1]
	else:
		lines = lines[1:]
	return "\n".join(lines).strip()


def extract_csv_content(response_body: str) -> str:
	try:
		payload: Any = json.loads(response_body)
	except json.JSONDecodeError:
		payload = None

	if isinstance(payload, str):
		csv_content = payload
	elif isinstance(payload, Mapping):
		csv_content = next(
			(payload[key] for key in ("csv", "content", "text") if key in payload),
			None,
		)
	elif payload is None:
		csv_content = response_body
	else:
		csv_content = None

	if not isinstance(csv_content, str):
		raise ValueError("API response must contain non-empty CSV text.")
	# Some providers wrap the CSV in ``` fences or prepend a byte-order mark.
	csv_content = _strip_markdown_fence(csv_content.replace("\ufeff", ""))
	if not csv_content:
		raise ValueError("API response must contain non-empty CSV text.")
	return csv_content


def parse_csv_content(csv_content: str) -> list[dict[str, str]]:
	reader = csv.DictReader(io.StringIO(csv_content, newline=""))
	if not reader.fieldnames:
		raise ValueError("CSV must include a header row.")

	headers = [header.strip() if header is not None else "" for header in reader.fieldnames]
	if any(not header for header in headers):
		raise ValueError("CSV headers must not be empty.")
	if len({header.casefold() for header in headers}) != len(headers):
		raise ValueError("CSV headers must be unique.")
	if any("\x00" in header for header in headers):
		raise ValueError("CSV headers must not contain NUL characters.")

	records: list[dict[str, str]] = []
	for line_number, row in enumerate(reader, start=2):
		if None in row or any(value is None for value in row.values()):
			raise ValueError(f"CSV row {line_number} has a different number of fields than its header.")
		records.append({header: row[original] for header, original in zip(headers, reader.fieldnames)})
	return records


def validate_mysql_identifier(identifier: str, label: str) -> str:
	if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", identifier, flags=re.ASCII):
		raise ValueError(
			f"Invalid {label}; use 1-64 letters, digits, or underscores, starting with a letter or underscore."
		)
	return identifier


def connect_mysql(*, host: str, port: int, user: str, password: str) -> Any:
	if not host.strip() or not user.strip():
		raise ValueError("MySQL host and username are required.")
	if not isinstance(port, int) or not 1 <= port <= 65535:
		raise ValueError("MySQL port must be an integer from 1 to 65535.")
	try:
		import mysql.connector
	except ImportError as error:
		raise RuntimeError(
			"MySQL support requires mysql-connector-python. Install the project requirements and try again."
		) from error
	return mysql.connector.connect(
		host=host,
		port=port,
		user=user,
		password=password,
		autocommit=False,
		connection_timeout=10,
	)


def save_records_to_mysql(
	connection: Any,
	records: list[dict[str, str]],
	*,
	database_name: str,
	table_name: str,
) -> int:
	validate_mysql_identifier(database_name, "database name")
	validate_mysql_identifier(table_name, "table name")
	if not records:
		raise ValueError("CSV must contain at least one data row.")
	headers = list(records[0])
	if not headers:
		raise ValueError("CSV must include at least one column.")
	if any(not header or "\x00" in header or len(header) > 64 for header in headers):
		raise ValueError("MySQL CSV headers must be 1-64 characters and must not contain NULs.")
	if any(set(record) != set(headers) for record in records):
		raise ValueError("CSV rows must have the same columns.")

	def quote_identifier(identifier: str) -> str:
		return "`" + identifier.replace("`", "``") + "`"

	database = quote_identifier(database_name)
	table = quote_identifier(table_name)
	columns = [quote_identifier(header) for header in headers]
	cursor = connection.cursor()
	try:
		cursor.execute(
			"SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = %s",
			(database_name,),
		)
		if cursor.fetchone() is None:
			cursor.execute(f"CREATE DATABASE {database}")
		cursor.execute(f"USE {database}")
		column_definitions = ", ".join(f"{column} TEXT" for column in columns)
		cursor.execute(f"CREATE TABLE IF NOT EXISTS {table} ({column_definitions})")
		# Provider output can have a different set of headers on a later run.
		# Keep the append-only table usable by adding new CSV columns as TEXT.
		cursor.execute(f"SHOW COLUMNS FROM {table}")
		existing_columns = {str(row[0]).casefold() for row in cursor.fetchall()}
		for header, column in zip(headers, columns):
			if header.casefold() not in existing_columns:
				cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
		column_list = ", ".join(columns)
		placeholders = ", ".join("%s" for _ in headers)
		cursor.executemany(
			f"INSERT INTO {table} ({column_list}) VALUES ({placeholders})",
			[tuple(record[header] for header in headers) for record in records],
		)
		connection.commit()
	except Exception:
		connection.rollback()
		raise
	finally:
		cursor.close()
	return len(records)


def save_provider_csv(
	source_text: str,
	csv_response: str,
	*,
	output_dir: str | Path = DEFAULT_CSV_DIR,
) -> dict[str, Any]:
	source_text = sanitize_source_text(source_text)
	if not source_text:
		raise ValueError("Source text must not be empty.")
	csv_content = extract_csv_content(csv_response)
	records = parse_csv_content(csv_content)
	if not records:
		raise ValueError("CSV must contain at least one data row.")
	csv_path = write_csv_file(csv_content, output_dir)
	return {"csv_path": csv_path, "record_count": len(records), "records": records}


def _write_csv_at(output_path: Path, filename: str, csv_content: str) -> Path:
	output_path.mkdir(parents=True, exist_ok=True)
	csv_path = output_path / filename
	csv_path.write_text(csv_content, encoding="utf-8", newline="")
	return csv_path


def write_csv_file(csv_content: str, output_dir: str | Path = DEFAULT_CSV_DIR) -> Path:
	"""Write raw CSV text to a unique UTF-8 file and return its path."""
	filename = f"parsed-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.csv"
	output_path = Path(output_dir)
	try:
		return _write_csv_at(output_path, filename, csv_content)
	except OSError:
		# The project folder may be read-only (e.g. inside Program Files).
		if output_path != DEFAULT_CSV_DIR:
			raise
		fallback = Path(tempfile.gettempdir()) / "text-relation-parser" / "temp-csv"
		return _write_csv_at(fallback, filename, csv_content)


def run_pipeline(
	source_text: str,
	*,
	endpoint_url: str | None = None,
	api_key: str | None = None,
	output_dir: str | Path = DEFAULT_CSV_DIR,
	api_caller: Callable[[str], str] | None = None,
) -> dict[str, Any]:
	source_text = sanitize_source_text(source_text)
	if not source_text:
		raise ValueError("Source text must not be empty.")

	if api_caller is None:
		response_body = send_payload_to_api(
			source_text,
			endpoint_url=endpoint_url,
			api_key=api_key,
		)
	else:
		response_body = api_caller(source_text)

	return save_provider_csv(source_text, response_body, output_dir=output_dir)
