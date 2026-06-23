from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import User


class UserRepository:

    async def get_all(self, db: AsyncSession, skip: int = 0, limit: int = 20):
        result = await db.execute(select(User).offset(skip).limit(limit))
        return result.scalars().all()

    async def get_by_id(self, db: AsyncSession, user_id: int):
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    async def get_by_email(self, db: AsyncSession, email: str):
        result = await db.execute(select(User).where(User.email == email))
        return result.scalars().first()

    async def create(self, db: AsyncSession, user: User):
        db.add(user)
        return user

    async def delete(self, db: AsyncSession, user: User):
        await db.delete(user)
