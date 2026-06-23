from fastapi import FastAPI
from app.routers.user_router import router as user_router
from app.middlewares.cors import setup_cors
from app.exceptions.handlers import user_not_found_handler, user_already_exists_handler
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException

app = FastAPI(title="System Python")

setup_cors(app)

app.add_exception_handler(UserNotFoundException, user_not_found_handler)
app.add_exception_handler(UserAlreadyExistsException, user_already_exists_handler)

app.include_router(user_router)
