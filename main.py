from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from DATABASE.db import engine, Base
from ROUTERS import superadmin, superadmin_orders, workhead, manager, auth

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Workflow Management System",
    description="API for managing workflow orders with multiple stages",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers with /api prefix
app.include_router(auth.router, prefix="/api")  # AUTH ROUTER ADDED
app.include_router(superadmin.router, prefix="/api")
app.include_router(superadmin_orders.router, prefix="/api")
app.include_router(workhead.router, prefix="/api")
app.include_router(manager.router, prefix="/api")

@app.get("/api")
def root():
    return {
        "message": "Workflow Management System API",
        "version": "2.0.0",
        "features": [
            "SuperAdmin Management",
            "Manager Dashboard",
            "WorkHead Order Management",
            "Password Reset Functionality"
        ],
        "docs": "/api/docs"
    }

@app.get("/api/health")
def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="172.18.100.89", port=8166, reload=True)