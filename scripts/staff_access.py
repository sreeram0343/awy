"""Run from the repository root with python -m scripts.staff_access."""

import argparse
import asyncio

from sqlalchemy import delete

from app.core.staff import issue_credential
from app.db.session import AsyncSessionLocal, engine
from app.models.staff import StaffCredential


async def main():
    parser = argparse.ArgumentParser(description="Manage pilot staff access")
    commands = parser.add_subparsers(dest="command", required=True)
    issue = commands.add_parser("issue", help="Issue or rotate a personal bearer credential")
    issue.add_argument("staff_id")
    issue.add_argument("dealership_id")
    issue.add_argument("role", choices=("viewer", "manager"))
    issue.add_argument("--hours", type=int, choices=range(1, 25), default=8)
    commands.add_parser("revoke").add_argument("staff_id")
    args = parser.parse_args()
    try:
        async with AsyncSessionLocal() as db:
            if args.command == "issue":
                print(await issue_credential(db, args.staff_id, args.dealership_id, args.role, args.hours))
            else:
                await db.execute(delete(StaffCredential).where(StaffCredential.staff_id == args.staff_id))
                await db.commit()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
