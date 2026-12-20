# PREVENTIQ AI — Setup, Deployment & Troubleshooting

## Local Prototype Setup (Windows PowerShell)
```powershell
# 1. Copy environment file
Copy-Item .env.example .env

# 2. Create Python 3.12 virtualenv & install dependencies
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r backend\requirements.txt

# 3. Generate clearly labeled synthetic demo CSVs
.\.venv\Scripts\python.exe datasets\generate_demo_datasets.py

# 4. Run Backend API (port 8000)
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

# 5. Run Frontend (new terminal, port 5173)
cd frontend
npm install
npm run dev
```

## Connecting Supabase (PostgreSQL + RLS + Private Storage)
1. Create a free Supabase project.
2. Execute `database/schema.sql` in the SQL Editor (creates all 30 tables, indexes, immutable audit trigger, and RLS policies).
3. Uncomment and run the `storage.buckets` SQL lines to create private `sensor-datasets` and `generated-reports` buckets.
4. Update `.env`:
   - `DATABASE_URL=postgresql+psycopg://...`
   - `SUPABASE_URL=https://<project>.supabase.co`
   - `SUPABASE_PUBLISHABLE_KEY=<anon-key>`
   - `SUPABASE_SECRET_KEY=<service-role-key>` (backend only!)

## Troubleshooting
- **Port 8000/5173 already in use**: Pass `--port 8001` to uvicorn and update `VITE_API_BASE_URL` in `.env`.
- **No Gemini/Groq key**: Expected — core ML works locally and the Assistant automatically uses deterministic SQL-grounded answers.
- **3D Twin unavailable**: Toggle **2D Schematic** in the Impact Simulator header; WebGL errors gracefully fall back automatically.
