# Inventory Manager

A small, local Flask application for tracking products, stock movements, and
low-stock items. Inventory is stored in SQLite; no external services or ORM are
used. Developed as a pilot application using a custom multi-agent software
development framework with human-approved validation and installation.

## Requirements

- Python 3.10 or later
- Flask (install from `requirements.txt`)

## Run locally

From this repository root, create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

On macOS/Linux, use `source .venv/bin/activate` instead of the PowerShell activation command.

The server listens only on `http://127.0.0.1:5000` and runs with debug mode
disabled.

## Features

- Create, edit, search, and archive products.
- Record incoming and outgoing stock while preventing negative balances.
- Review current stock, stock movement history, and low-stock alerts.
- Protect browser form submissions with session-based CSRF tokens.

The SQLite database is created at `instance/inventory.db`. Archived products are
hidden from active inventory views while their stock movement history is
preserved.

## Tests

Run the application tests from this directory:

```powershell
python -m unittest discover -s tests -v
```
