# InvoiceCheck

Release Stage A provides a FastAPI health endpoint and a React start page served by Vite.

## Demo data

From `backend/`, run `python -m alembic upgrade head` followed by
`python -m scripts.seed_demo` using the backend virtual environment.
For known login passwords set `DEMO_EMPLOYEE_PASSWORD` and `DEMO_MANAGER_PASSWORD`
in `backend/.env` before the first seed. Otherwise passwords are random and discarded.
Accounts are `employee@invoicecheck.example` and `manager@invoicecheck.example`.
Reruns preserve passwords and spending. The IT budget uses the current month.
The five invoices are database fixtures without uploaded files.

## Backend

Run these PowerShell commands from the repository root with Python 3.11.
Skip virtual environment creation if `backend/.venv` already exists.

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
Set-Location backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Open [the health endpoint](http://127.0.0.1:8000/health) to check for
`{"status":"ok"}`. It requires no credentials.

For local configuration, copy `.env.example` to `backend/.env` only if
that file is absent. Replace placeholders locally. Process environment
variables take precedence. Keep credentials out of the frontend.

## Frontend

In a second terminal at the repository root, use Node.js 22.12 or newer.

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the URL printed by Vite. Run `npm run build` to generate `frontend/dist/`.
