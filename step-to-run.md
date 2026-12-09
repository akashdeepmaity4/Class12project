1. Copy or clone the project onto the other PC. `local_config.py` is git-ignored, so it won’t come over through Git.

2. In the project root, copy `local_config.example.py` to `local_config.py` and paste your Gemini key:

   ```python
   LOCAL_API_KEYS = {"Google Gemini": "paste-your-real-key-here"}
   ```

   Replace the placeholder with the actual key. Keep this file private and out of Git (it is already ignored).

3. Open a terminal in the project folder and start the app:

   ```powershell
   python run.py
   ```

   `Pillow` and `tkinter-unblur` are bundled in `vendor/`, so no install step is needed for the UI. `tkinter` is part of Python, and `mysql-connector-python` is expected to be installed already (only needed for MySQL output). If you delete `vendor/`, install everything instead:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Select **Google Gemini** and enter `passwordlocal` in the API key field. It must match exactly, including lowercase letters.

5. To also save results to MySQL, choose **MySQL** in the app and enter the server connection details. Use `localhost` if MySQL runs on that same PC; for a server on another machine, use that server’s address. The MySQL user needs permission to create the database and table and insert rows.

The app saves CSV files in `temp-csv/`; the preview reads from those files.
