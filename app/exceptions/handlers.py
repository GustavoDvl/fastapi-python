from fastapi import Request
from fastapi.responses import JSONResponse
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException


async def user_not_found_handler(request: Request, exc: UserNotFoundException):
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc)},
    )


async def user_already_exists_handler(request: Request, exc: UserAlreadyExistsException):
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc)},
    )
