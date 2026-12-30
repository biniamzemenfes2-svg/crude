from collections.abc import AsyncGenerator
import uuid
from sqlalchemy import Column, String, Text, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
# from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, DeclarativeBase
from datetime import datetime
from fastapi_users.db import SQLAlchemyBaseUserTableUUID, SQLAlchemyUserDatabase
from fastapi import Depends


DATABASE_URL = 'sqlite+aiosqlite:///./test.db'

class base(DeclarativeBase):
    pass

class User(base, SQLAlchemyBaseUserTableUUID):
    post = relationship("Post", back_populates="user")

class Post(base):
    __tablename__ = 'posts'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('user.id'), nullable=False)
    caption = Column(Text)
    url = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="post")#one to many relationship between user and post

engine = create_async_engine(DATABASE_URL)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)
async def create_db_and_tables():
    async with engine.begin() as conn:
        await conn.run_sync(base.metadata.create_all)
    
async def get_async_session() -> AsyncGenerator[AsyncSession, None]:# help us access the database session in our endpoints read and write data to the database and form the database connection pool
    async with async_session_maker() as session:
        yield session

async def get_user_db(session: AsyncSession = Depends(get_async_session)):#gave as the database session to the SQLAlchemyUserDatabase class which is responsible for handling user-related database operations such as creating, updating, and deleting users. It also provides methods for querying users based on their email or ID.
    yield SQLAlchemyUserDatabase(session, User)