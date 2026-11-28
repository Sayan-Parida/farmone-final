# FarmOne

FarmOne lets you select a location in India, review its weather and soil data,
rank crop suitability with a Random Forest model, and compare yield estimates
from a Gradient Boosting model. FarmBot answers farming questions through
OpenRouter. The trained models are included in the repository.

## Run locally

Use Node.js 24 and Python 3.13 for the same versions used during local verification.
Run the following from the repository root in PowerShell:

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

Create `.env.local` at the repository root:

```dotenv
NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000
```

Create `backend/.env` with your provider credentials:

```dotenv
OPENWEATHER_API_KEY=your_openweather_key
OPENROUTER_API_KEY=your_openrouter_key
```

Start the backend in one terminal and the frontend in another:

```powershell
# Terminal 1
cd backend
..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

# Terminal 2, from the repository root
npm run dev
```

Open [FarmOne](http://localhost:3000) or the [API docs](http://127.0.0.1:8000/docs).
