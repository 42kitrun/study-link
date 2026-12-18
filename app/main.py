from fastapi import FastAPI

app = FastAPI(title="study-link")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
