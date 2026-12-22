"""Karbantartó vezérlő: ütemezett aszinkron állapotellenőrzés és backup."""

import argparse
import asyncio
import logging
import os
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

from maintenance.backup import create_backup, restore_and_verify
from maintenance.render_client import RenderClient

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def should_replace_database(
    status: str | None, expires_at: str | None, now: datetime | None = None
) -> tuple[bool, str]:
    """Eldönti, hogy szükséges-e az adatbázis-példány cseréje."""
    current = now or datetime.now(timezone.utc)
    if not status:
        return False, "Nincs állapotinformáció – csere nem indokolt."
    if expires_at:
        expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        days_left = (expiry - current).days
        if days_left <= 3:
            return True, f"A példány {days_left} napon belül lejár."
    return False, f"Állapot rendben ({status}), csere nem szükséges."


async def run_status_check() -> None:
    """Aszinkron állapotellenőrzés futtatása."""
    api_key = os.getenv("RENDER_API_KEY", "")
    postgres_id = os.getenv("RENDER_POSTGRES_ID", "")

    if not api_key or not postgres_id or api_key.startswith("your_"):
        logger.info("Helyi mód: RENDER_API_KEY vagy RENDER_POSTGRES_ID nincs beállítva.")
        return

    client = RenderClient(api_key=api_key)
    try:
        info = await client.get_postgres_status(postgres_id)
        status = info.get("status")
        expires_at = info.get("expiresAt")
        replace, reason = should_replace_database(status, expires_at)
        logger.info("Render DB ellenőrzés: status=%s | replace=%s | %s", status, replace, reason)
    except Exception as exc:
        logger.error("Sikertelen Render API ellenőrzés: %s", exc)


async def run_scheduler(interval_minutes: int) -> None:
    """Elindítja az ütemezett aszinkron ellenőrzéseket."""
    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_status_check, "interval", minutes=interval_minutes)
    scheduler.start()
    logger.info("Karbantartó ütemező elindult (intervallum: %d perc).", interval_minutes)
    await run_status_check()
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Karbantartó ütemező leállítva.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Adatbázis karbantartó vezérlő")
    parser.add_argument("--backup-only", action="store_true", help="Helyi backup készítése")
    parser.add_argument("--verify-backup", type=str, help="Backup visszaállítási próba izolált SQLite DB-be")
    parser.add_argument("--interval", type=int, default=60, help="Ellenőrzési intervallum percben")
    args = parser.parse_args()

    db_url = os.getenv("DATABASE_URL", "sqlite:///./inventory.db")

    if args.backup_only:
        path = create_backup(db_url)
        print(f"Backup elkészült: {path}")
        return

    if args.verify_backup:
        test_url = "sqlite:///./verify_restore.db"
        result = restore_and_verify(args.verify_backup, test_url)
        print(f"Ellenőrzés sikeres: {result}")
        return

    asyncio.run(run_scheduler(interval_minutes=args.interval))


if __name__ == "__main__":
    main()