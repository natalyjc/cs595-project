# ClimateRisk AI

## How to Run

1. Install Node.js and Python.
2. Open the project folder in VS Code.
3. In a terminal, run:

```bash
cd frontend
npm install
npm run build
```

4. Open a second terminal from the main project folder and run:

```bash
cd backend
python -m pip install fastapi uvicorn
python -m uvicorn main:app --host 127.0.0.1 --port 3000
```

5. Open http://127.0.0.1:3000 in your browser.
