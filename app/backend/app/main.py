from fastapi import FastAPI

app = FastAPI()

# README - This is the file where our API endpoints will live. We can put the logic in other files, but this is where all our endpoints will live.

@app.get("/health")
def health_check():
    return {"status": "ok"}