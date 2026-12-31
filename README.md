# QueueCare Clinic Appointment System

A lightweight clinic appointment and queue management web application built with **FastAPI** and vanilla HTML/JavaScript (`static/index.html`), paired with automated **API** (`pytest` + `TestClient`) and **UI** (`pytest-playwright`) test suites.

## 1. Prerequisites

- **Python 3.10+**
- **Git**
- **Chromium** (installed via Playwright)

## 2. How to Install Dependencies

1. Clone the repository and enter the project directory:
   ```bash
   git clone https://github.com/chisomogwo21/queuecare-qa.git
   cd queuecare-qa
   ```

2. Create and activate a virtual environment (`venv`):
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Install Chromium for Playwright:
   ```bash
   playwright install chromium
   ```

## 3. Environment Variables

No `.env` file or external API keys are needed. Everything runs out of the box using in-memory Python lists and dictionaries (`users`, `tokens`, and `appointments`).

## 4. Starting the Application

Run the FastAPI server from the project root:

```bash
uvicorn main:app --reload
```

- **Web App:** http://127.0.0.1:8000
- **API Docs (Swagger UI):** http://127.0.0.1:8000/docs

## 5. Default Test Credentials

Because data is stored in memory, user accounts reset whenever the server restarts. Both test suites clear state and register fresh users automatically on each run.

For manual testing in the browser or Swagger UI, register an account using `"patient"` or `"staff"` roles, such as:

| Role | Name | Email | Password |
| :--- | :--- | :--- | :--- |
| `patient` | Alice Patient | `alice@example.com` | `Password123` |
| `staff` | Clinic Staff | `staff@example.com` | `Password123` |

## 6. Running API Tests

With your virtual environment active, run:

```bash
pytest tests/test_api.py -v
```

## 7. Running UI Tests

With your virtual environment active, run:

```bash
pytest tests/test_ui.py -v
```

*(Note: The UI suite starts a background server on port `8001` automatically, so you do not need to run Uvicorn separately.)*

To run all 23 tests at once:

```bash
pytest -v
```
