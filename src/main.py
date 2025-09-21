from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi_pagination import add_pagination

from src.dependencies import Environment
from src.dependencies.config import Config, get_config
from src.dependencies.logger import Logger, get_logger
from src.exceptions import BaseError
from src.routers import HealthRouter, SampleRouter
from src.schemas import Response
#tambahan
from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import List
import google.generativeai as genai
from google.generativeai.types import GenerationConfig
import json
import uvicorn
import io
import os
from dotenv import load_dotenv
load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    from src.dependencies import database, logger, tracer

    await database.init()
    await logger.init()
    await tracer.init()
    yield


config: Config = get_config()
logger: Logger = get_logger()


title = "Service Name - Swagger UI"  # TODO: service name


app = FastAPI(
    lifespan=lifespan,
    title=title,
    contact={
        "name": "Author - Devoteam",  # TODO: author name
        "url": "https://example.com",  # TODO: domain name
        "email": "author@example.com",  # TODO: author email
    },
    docs_url=None,
)


# ===============
# Middlewares
# ===============
add_pagination(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===============
# Routers
# ===============
app.include_router(HealthRouter)
app.include_router(SampleRouter)


# ===============
# Handlers
# ===============
@app.exception_handler(BaseError)
async def http_exception_handler(request, exception):
    logger.error(exception.message, exc_info=True)
    return JSONResponse(
        status_code=exception.status_code,
        content={
            "status_code": exception.status_code,
            "message": exception.message,
            "data": None,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exception):
    data = {}
    for error in exception.errors():
        loc, msg = error["loc"], error["msg"]
        filtered_loc = loc[1:] if loc[0] in ("body", "query", "path") else loc
        field_string = ".".join(filtered_loc)
        if field_string not in data:
            data[field_string] = []
        data[field_string].append(msg)

    return JSONResponse(
        status_code=400,
        content={
            "status_code": 400,
            "message": "Validation Error",
            "data": data,
        },
    )


# ===============
# Base Routers
# ===============
@app.get("/docs", include_in_schema=False)
async def swagger_ui_html():
    if config.environment == Environment.PRODUCTION:
        return Response(
            status=status.HTTP_404_NOT_FOUND, message="404 Not Found"
        )

    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=title,
        swagger_ui_parameters=app.swagger_ui_parameters,
    )


@app.get("/", include_in_schema=False)
async def home():
    if config.environment == Environment.PRODUCTION:
        return Response(
            status=status.HTTP_404_NOT_FOUND, message="404 Not Found"
        )

    return RedirectResponse("/docs")


# ===============
# WSGI
# ===============
def server():
    uvicorn.run(
        app="src:app",
        host=config.host,
        port=config.port,
        log_level=config.logging.level.lower(),
        reload=True if config.environment == Environment.DEVELOPMENT else False,
    )


API_KEY = os.getenv("GEMINI_API_KEY")
model = genai.GenerativeModel('gemini-1.5-pro-latest')

genai.configure(api_key=API_KEY)

app = FastAPI()

class PosterInfo(BaseModel):
    data_size: str
    price: str

gemini_response_schema = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "data_size": {"type": "STRING", "description": "Ukuran kuota data, cth: '1.5GB'"},
            "price": {"type": "STRING", "description": "Harga paket, cth: 'Rp 25.000'"},
        },
    },
}

@app.post("/extract-poster-info", response_model=List[PosterInfo])
async def extract_poster_info(file: UploadFile = File(...)):
    try:
        image_data = await file.read()
        
        prompt_parts = [
            "Ekstrak kuota data dan harga dari poster ini. Berikan hasilnya dalam format JSON.",
            {"mime_type": file.content_type, "data": image_data},
        ]
        
        generation_config = GenerationConfig(
            response_mime_type="application/json",
            response_schema=gemini_response_schema
        )
        
        response = model.generate_content(
            contents=prompt_parts,
            generation_config=generation_config
        )
        
        json_string = response.text
        list_of_dicts = json.loads(json_string)
        
        validated_list: List[PosterInfo] = [PosterInfo(**item) for item in list_of_dicts]
        
        return validated_list

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Terjadi kesalahan saat memproses gambar: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)