from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.services.imap_worker import process_unseen

scheduler = AsyncIOScheduler(timezone="UTC")


def start_scheduler() -> None:
    # Do not start an idle scheduler or create background threads when IMAP is disabled.
    if not all((settings.imap_host, settings.imap_username, settings.imap_password.get_secret_value(), settings.allowed_senders)):
        return
    if scheduler.running:
        return
    scheduler.add_job(
        process_unseen,
        trigger="interval",
        seconds=settings.imap_poll_seconds,
        id="imap-payments",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
