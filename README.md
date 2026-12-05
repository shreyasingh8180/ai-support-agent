# AI Customer Support Agent

## Day 1 setup
    cd backend
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env             # Windows: copy .env.example .env
    # edit .env and paste your Neon connection string
    python -m app.seed
    uvicorn app.main:app --reload

Open http://127.0.0.1:8000/orders/1 or http://127.0.0.1:8000/docs
