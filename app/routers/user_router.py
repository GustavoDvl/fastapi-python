from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_db
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.services.user_service import UserService
from app.repositories.user_repository import UserRepository

router = APIRouter(prefix="/users", tags=["Users"])


def get_service() -> UserService:
    return UserService(repository=UserRepository())


@router.get("/", response_model=list[UserResponse])
async def get_all(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
):
    return await service.get_all(db, skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_by_id(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
):
    return await service.get_by_id(db, user_id)


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
):
    return await service.create(db, data)


@router.patch("/{user_id}", response_model=UserResponse)
async def update(
    user_id: int,
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
):
    return await service.update(db, user_id, data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
):
    await service.delete(db, user_id)
