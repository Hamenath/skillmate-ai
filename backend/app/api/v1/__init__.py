from fastapi import APIRouter

from app.api.v1 import auth, gaps, interviews, jobs, jobs_jobs, resumes, roadmaps, roles, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(resumes.router)
api_router.include_router(gaps.router)
api_router.include_router(roadmaps.router)
api_router.include_router(interviews.router)
api_router.include_router(jobs_jobs.router)  # before /jobs/{id}
api_router.include_router(jobs.router)
