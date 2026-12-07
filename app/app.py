from fastapi import FastAPI, HTTPException, File , UploadFile, Form, Depends
from app.schemas import PostCreate, UserRead, UserCreate, UserUpdate
from app.db import Post, create_db_and_tables, get_async_session
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
from sqlalchemy import select
from app.images import imagekit
from imagekitio.models.UploadFileRequest import UploadFileRequest 
import os
import uuid
import shlex
from app.user import current_user, auth_backend, fastapi_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(fastapi_users.get_auth_router(auth_backend), prefix="/auth/jwt", tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_reset_password_router(), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_verify_router(), prefix="/auth", tags=["auth"])


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    caption:str = Form(""),
    session:AsyncSession = Depends(get_async_session)
):
    temp_file_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as temp_file:
            temp_file_path = temp_file.name
            shutil.copyfileobj(file.file, temp_file)
        upload_request = imagekit.upload_file(
            file=open(temp_file_path, 'rb'),
            file_name=file.filename,
            options=UploadFileRequest(use_unique_file_name=True, tags=["backend-upload"])
        )
        if upload_request.response_metadata.http_status_code == 200:
            post = Post(
                caption = caption,
                url = upload_request.url,
                file_type = "video" if file.content_type.startswith("video/") else "image",
                file_name = upload_request.name,
            )
            session.add(post)
            await session.commit()
            await session.refresh(post)
            return post
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.get("/feed")
async def get_feed(
    session:AsyncSession = Depends(get_async_session)
):
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))
    posts = [row[0] for row in result.all()]

    posts_data = []
    for post in posts:
        posts_data.append({
            "id": str(post.id),
            "caption": post.caption,
            "url": post.url,
            "file_type": post.file_type,
            "file_name": post.file_name,
            "created_at": post.created_at.isoformat() if post.created_at else None
        })
    return f"posts: {posts_data}"

@app.get("/post/{post_id}")
async def get_post(
    post_id: str,
    session:AsyncSession = Depends(get_async_session)
):
    result = await session.execute(select(Post).where(Post.id == post_id))
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    return {
        "id": str(post.id),
        "caption": post.caption,
        "url": post.url,
        "file_type": post.file_type,
        "file_name": post.file_name,
        "created_at": post.created_at.isoformat() if post.created_at else None
    }

    @app.delete("/post/{post_id}")
    async def delete_post(post_id:str, session:AsyncSession = Depends(get_async_session)):
        try:
            post_uuid = uuid.UUID(post_id)  # Validate UUID format
            result = await session.execute(select(Post).where(Post.id == post_uuid))
            post  = result.scalar_one_or_none()
            if not post:
                raise HTTPException(status_code=404, detail="Post not found")
            await session.delete(post)
            await session.commit()
            return {"message": "Post deleted successfully"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))