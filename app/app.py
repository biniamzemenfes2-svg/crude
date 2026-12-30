
import os
import uuid
import tempfile
import shutil
import asyncio

from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, File, UploadFile, Form, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.schemas import PostCreate, UserRead, UserCreate, UserUpdate
from app.db import Post, create_db_and_tables, get_async_session, User
from app.images import imagekit
from app.user import current_active_user, auth_backend, fastapi_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"]
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"]
)
app.include_router(
    fastapi_users.get_reset_password_router(),
    prefix="/auth",
    tags=["auth"]
)
app.include_router(
    fastapi_users.get_verify_router(),
    prefix="/auth",
    tags=["auth"]
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"]
)


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    caption: str = Form(""),
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
    user=Depends(current_user)
):
    temp_file_path = None

    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="Filename is required")

        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=os.path.splitext(file.filename)[1]
        ) as temp_file:
            temp_file_path = temp_file.name
            shutil.copyfileobj(file.file, temp_file)

        # Upload using the installed ImageKit SDK
        with open(temp_file_path, "rb") as image_file:
            upload_response = await asyncio.to_thread(
                imagekit.files.upload,
                file=image_file,
                file_name=file.filename,
                use_unique_file_name=True,
                tags=["backend-upload"]
            )

        # Save post in the database
        post = Post(
            user_id=user.id,
            caption=caption,
            url=upload_response.url,
            file_type=(
                "video"
                if (file.content_type or "").startswith("video/")
                else "image"
            ),
            file_name=upload_response.name,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None)
        )

        session.add(post)
        await session.commit()
        await session.refresh(post)

        return {
            "message": "File uploaded successfully",
            "id": str(post.id),
            "caption": post.caption,
            "url": post.url,
            "file_type": post.file_type,
            "file_name": post.file_name
        }

    except HTTPException:
        raise

    except Exception as e:
        await session.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Upload failed: {str(e)}"
        )

    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

        await file.close()


@app.get("/feed")
async def get_feed(
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user)
):
    result = await session.execute(
        select(Post).order_by(Post.created_at.desc())
    )

    posts = [row[0]for row in result.all()]

    return [
        {
            "id": str(post.id),
            "caption": post.caption,
            "url": post.url,
            "file_type": post.file_type,
            "file_name": post.file_name,
            "created_at": (
                post.created_at.isoformat()
                if post.created_at else None
            )
        }
        for post in posts
    ]


@app.get("/post/{post_id}")
async def get_post(
    post_id: str,
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user)
):
    try:
        post_uuid = uuid.UUID(post_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid post ID")

    result = await session.execute(
        select(Post).where(Post.id == post_uuid)
    )

    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return {
        "useer_id": str(post.user_id),
        "id": str(post.id),
        "caption": post.caption,
        "url": post.url,
        "file_type": post.file_type,
        "file_name": post.file_name,
        "created_at": (
            post.created_at.isoformat()
            if post.created_at else None
        ),
        "is_owner": post.user_id == user.id,
        "email": post.user.email if post.user else None,
    }


@app.delete("/post/{post_id}")
async def delete_post(
    post_id: str,
    session: AsyncSession = Depends(get_async_session)
):
    try:
        post_uuid = uuid.UUID(post_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid post ID")

    result = await session.execute(
        select(Post).where(Post.id == post_uuid)
    )

    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    if post.user_id != user.id:
        raise HTTPException(status_code=403, detail="You are not authorized to delete this post")


    await session.delete(post)
    await session.commit()

    return {"message": "Post deleted successfully"}
