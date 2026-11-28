from __future__ import annotations

from fastapi import APIRouter

from app.ai.skill_normalizer import get_taxonomy
from app.api.deps import DB, CurrentUser
from app.schemas.common import ERRORS
from app.schemas.domain import RoleDetail, RoleSummary
from app.services.roles import get_role_by_slug, list_roles, question_bank

router = APIRouter(prefix="/roles", tags=["roles"], responses=ERRORS)


@router.get("", response_model=list[RoleSummary])
async def roles(db: DB, _: CurrentUser) -> list[RoleSummary]:
    return [RoleSummary.model_validate(r) for r in await list_roles(db)]


@router.get("/{slug}", response_model=RoleDetail)
async def role(slug: str, db: DB, _: CurrentUser) -> RoleDetail:
    r = await get_role_by_slug(db, slug)
    tax = get_taxonomy()
    skills = [
        {
            "slug": s,
            "name": tax.name(s),
            "category": tax.category(s),
            "weight": w,
            "resources": r.meta.get("resources", {}).get(s, []),
        }
        for s, w in sorted(r.required_skills.items(), key=lambda kv: -kv[1])
    ]
    return RoleDetail(
        id=r.id,
        slug=r.slug,
        title=r.title,
        description=r.description,
        required_skills=skills,
        prerequisites=r.meta.get("prerequisites", {}),
        mini_projects=r.meta.get("mini_projects", []),
        question_count=len(question_bank(r.slug)),
    )
