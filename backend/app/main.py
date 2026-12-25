import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

# Import Routers
from app.api.history_routes import router as history_router
from app.api.geography_map_routes import router as map_router
from app.api.routes_papers import router as papers_router
from app.api.geography_image_routes import router as image_analysis_router
from app.api.history_sources_routes import router as history_sources_router
from app.api.math_routes import router as math_router
from app.api.economics_routes import router as economics_router
from app.api.economics_paper2_routes import router as economics_paper2_router
from app.api.ocr_routes import router as ocr_router
from app.api.weakness_routes import router as weakness_router
from app.api.assessment_routes import router as assessment_router
from app.api.quiz_routes import router as quiz_router

app = FastAPI(title=settings.app_name)

# Enable CORS for frontend
origins = ["*"] # Broaden for development, tighten later if needed

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health / Root routes
@app.get("/")
def root():
    return {
        "status": "ok",
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# Include API Routers
app.include_router(history_router)
app.include_router(map_router)
app.include_router(papers_router)
app.include_router(image_analysis_router)
app.include_router(history_sources_router)
app.include_router(math_router)
app.include_router(economics_router)
app.include_router(economics_paper2_router)
app.include_router(ocr_router)
app.include_router(weakness_router)
app.include_router(assessment_router)
app.include_router(quiz_router)

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
