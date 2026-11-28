"""Management commands.

python -m app.cli migrate                 # alembic upgrade head, guarded by a Postgres advisory lock
python -m app.cli seed                    # idempotent: skills, roles, questions check, sample jobs
python -m app.cli import-jobs FILE        # import jobs from .json or .csv (upsert by external_id)
python -m app.cli embed-jobs [--all]      # (re)compute job embeddings
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import make_engine

log = get_logger("app.cli")
BACKEND_DIR = Path(__file__).resolve().parents[1]
MIGRATION_LOCK_ID = 727_274_001


async def migrate(url: str | None = None) -> None:
    from alembic.config import Config

    from alembic import command

    engine = make_engine(url, null_pool=True)
    async with engine.connect() as conn:
        pg = conn.dialect.name == "postgresql"
        if pg:
            await conn.execute(text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
            await conn.commit()
        try:

            def _upgrade(sync_conn: Any) -> None:
                cfg = Config(str(BACKEND_DIR / "alembic.ini"))
                cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
                cfg.attributes["connection"] = sync_conn
                command.upgrade(cfg, "head")

            await conn.run_sync(_upgrade)
            await conn.commit()
        finally:
            if pg:
                await conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID})
                await conn.commit()
    await engine.dispose()
    log.info("migrations_applied")


async def seed_db(db: AsyncSession, data_dir: Path) -> dict[str, Any]:
    from app.models import Role, Skill
    from app.services.job_matching import import_jobs, load_job_file

    skills = json.loads((data_dir / "skills.json").read_text())["skills"]
    existing = {s.slug: s for s in (await db.execute(select(Skill))).scalars()}
    created_skills = 0
    for s in skills:
        row = existing.get(s["slug"])
        if row is None:
            db.add(Skill(slug=s["slug"], name=s["name"], category=s["category"], aliases=s.get("aliases", [])))
            created_skills += 1
        else:
            row.name, row.category, row.aliases = s["name"], s["category"], s.get("aliases", [])
    await db.flush()

    roles = json.loads((data_dir / "roles.json").read_text())["roles"]
    existing_roles = {r.slug: r for r in (await db.execute(select(Role))).scalars()}
    created_roles = 0
    for r in roles:
        meta = {
            "prerequisites": r.get("prerequisites", {}),
            "resources": r.get("resources", {}),
            "mini_projects": r.get("mini_projects", []),
        }
        role_row = existing_roles.get(r["slug"])
        if role_row is None:
            db.add(
                Role(
                    slug=r["slug"],
                    title=r["title"],
                    description=r["description"],
                    required_skills=r["required_skills"],
                    meta=meta,
                )
            )
            created_roles += 1
        else:
            role_row.title, role_row.description, role_row.required_skills, role_row.meta = (
                r["title"],
                r["description"],
                r["required_skills"],
                meta,
            )
    await db.flush()

    question_files = sorted((data_dir / "questions").glob("*.json"))
    q_total = 0
    role_slugs = {r["slug"] for r in roles}
    for f in question_files:
        qs = json.loads(f.read_text())["questions"]
        if f.stem not in role_slugs or len(qs) < 15:
            raise SystemExit(f"Invalid question bank {f.name}")
        q_total += len(qs)

    jobs = await import_jobs(db, load_job_file(data_dir / "sample_jobs.json"))
    await db.commit()
    return {
        "skills_total": len(skills),
        "skills_created": created_skills,
        "roles_total": len(roles),
        "roles_created": created_roles,
        "question_banks": len(question_files),
        "questions": q_total,
        "jobs": jobs,
    }


async def _with_session(fn: Any, *args: Any) -> Any:
    engine = make_engine(null_pool=True)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with maker() as db:
            result = await fn(db, *args)
            await db.commit()
            return result
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    configure_logging(get_settings().log_level)
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    sub.add_parser("seed")
    imp = sub.add_parser("import-jobs")
    imp.add_argument("file", type=Path)
    emb = sub.add_parser("embed-jobs")
    emb.add_argument("--all", action="store_true")
    args = p.parse_args(argv)

    if args.cmd == "migrate":
        asyncio.run(migrate())
        print("migrations applied")
    elif args.cmd == "seed":
        res = asyncio.run(_with_session(seed_db, get_settings().data_dir))
        print(json.dumps(res, indent=2))
    elif args.cmd == "import-jobs":
        from app.services.job_matching import import_jobs, load_job_file

        res = asyncio.run(_with_session(import_jobs, load_job_file(args.file)))
        print(json.dumps(res, indent=2))
        return 1 if res["errors"] and not (res["created"] or res["updated"]) else 0
    elif args.cmd == "embed-jobs":
        from app.services.job_matching import embed_jobs

        n = asyncio.run(_with_session(embed_jobs, not args.all))
        print(f"embedded {n} jobs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
