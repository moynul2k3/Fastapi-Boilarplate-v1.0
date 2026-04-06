import utils.http_session
import utils.transport
import utils.session
import os
from tortoise.contrib.fastapi import register_tortoise
from app.config import TORTOISE_ORM
import importlib
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from app.task_config import start_scheduler

from app.config import settings, init_db
from app.redis import init_redis, redis_client
from app.routes import register_routes
from app.utils.sync_permissions import sync_permissions
from app.utils.auto_routing import get_module
from fastapi.templating import Jinja2Templates
from app.dummy.user import seed_dummy_users
from app.dummy.platform_settings import seed_platform_settings


# import logging
# logging.basicConfig(level=logging.DEBUG)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    init_redis()
    start_scheduler()
    await sync_permissions()
    if settings.DEBUG:
        await seed_dummy_users()
        await seed_platform_settings()

    for app_name in get_module(base_dir="applications"):
        try:
            importlib.import_module(f"applications.{app_name}.signals")
        except ModuleNotFoundError:
            print(f">> Warning: No signals.py in '{app_name}' sub-app.")
    yield
    if redis_client:
        await redis_client.aclose()
    print("Application shutdown complete.")


app = FastAPI(lifespan=lifespan, debug=settings.DEBUG)
register_tortoise(
    app,
    config=TORTOISE_ORM,
    generate_schemas=False,
)
register_routes(app)

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="templates/static"), name="static")
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    routes = get_module()
    routes.sort()
    html_file = "development.html" if settings.ENV == 'development' else "index.html"
    return templates.TemplateResponse(
        html_file,
        {
            "request": request,
            "routes": routes,
            "image_url": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1920&q=80"
        }
    )




if settings.DEBUG:
    origins = [
        "http://localhost:3000",
    ]
else:
    origins = [
        settings.FRONTEND_URL.rstrip("/"),
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


os.makedirs(settings.MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")
