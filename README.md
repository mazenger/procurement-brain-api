# Procurement Brain - FastAPI backend

Quick instructions to run and connect to Oracle.

Environment variables (example):

```
ORACLE_USER=your_user
ORACLE_PASSWORD=your_password
# Use ORACLE_TNS if you have a TNS name configured (preferred), otherwise ORACLE_DSN (EZCONNECT)
ORACLE_TNS=MY_TNS_ALIAS
ORACLE_DSN=host:port/service_name
ORACLE_ENCODING=UTF-8
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the app with uvicorn:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Notes:
- The project uses SQLAlchemy + cx_Oracle. Ensure Oracle Instant Client and cx_Oracle are properly installed on your system.
- For production use a proper migration tool (alembic) rather than `Base.metadata.create_all()`.
