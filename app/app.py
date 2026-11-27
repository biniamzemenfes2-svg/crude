from fastapi import FastAPI, HTTPException

app = FastAPI()


text_post = {}

@app.get("/post")
def get_all_posts(limit: int = 10):
    if limit:
        return list(text_post.values())[:limit]
    return text_post


@app.get("/post/{id}")
def get_post(id: int):
    if id not in text_post:
        raise HTTPException(status_code=404, detail="Post not found")
    return text_post.get(id)

@app.post("/post")
def create_post():
    pass
