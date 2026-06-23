from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException


class UserService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def get_all(self, db: AsyncSession, skip: int = 0, limit: int = 20):
        return await self.repository.get_all(db, skip=skip, limit=limit)

    async def get_by_id(self, db: AsyncSession, user_id: int):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        return user

    async def create(self, db: AsyncSession, data: UserCreate):
        existing = await self.repository.get_by_email(db, data.email)
        if existing:
            raise UserAlreadyExistsException(data.email)
        user = User(name=data.name, email=data.email)
        await self.repository.create(db, user)
        await db.commit()
        await db.refresh(user)
        return user

    async def update(self, db: AsyncSession, user_id: int, data: UserUpdate):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        if data.name is not None:
            user.name = data.name
        if data.email is not None:
            user.email = data.email
        await db.commit()
        await db.refresh(user)
        return user

    async def delete(self, db: AsyncSession, user_id: int):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        await self.repository.delete(db, user)
        await db.commit()
