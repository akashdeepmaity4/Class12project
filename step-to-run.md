1. Copy or clone the project onto the other PC. `local_config.py` is git-ignored, so it won’t come over through Git.

2. In the project root, create `local_config.py` with your Gemini key:

   ```python
   LOCAL_API_KEYS = {"Google Gemini": "paste-your-real-key-here"}
   ```

   Replace the placeholder with the actual key. Keep this file private and out of Git.

3. Open a terminal in the project folder, install dependencies for the same Python interpreter, and start the app:

   ```powershell
   python -m pip install -r requirements.txt
   python run.py
   ```

4. Select **Google Gemini** and enter `passwordlocal` in the API key field. It must match exactly, including lowercase letters.

5. To also save results to MySQL, choose **MySQL** in the app and enter the server connection details. Use `localhost` if MySQL runs on that same PC; for a server on another machine, use that server’s address. The MySQL user needs permission to create the database and table and insert rows.

The app saves CSV files in `temp-csv/`; the preview reads from those files.
