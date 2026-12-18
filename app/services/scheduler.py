import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.services.installation import mailbox, relay_ready
from app.core.config import settings
from app.core.database import SessionLocal
from app.services.email_notifications import delivery_is_configured, dispatch_pending_emails
from app.services.imap_worker import process_unseen
from app.services.collection import run_collection

scheduler = AsyncIOScheduler(timezone="UTC")


def start_scheduler() -> None:
    if scheduler.running:
        return
    # Tests exercise the queues directly and must never contact external mailboxes.
    if os.environ.get("PATCH009_TEST_MODE") == "1":
        return
    imap_is_configured = all((
        settings.imap_host,
        mailbox(),
        settings.imap_password.get_secret_value(),
        settings.allowed_senders,
    ))
    if imap_is_configured:
        scheduler.add_job(
            process_unseen,
            trigger="interval",
            seconds=settings.imap_poll_seconds,
            id="imap-payments",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
    if delivery_is_configured() or relay_ready():
        scheduler.add_job(
            run_collection, trigger="cron", hour="8-20", minute=0, timezone="America/Bogota",
            id="collection-reminders",
            replace_existing=True, max_instances=1, coalesce=True,
        )
    if delivery_is_configured():
        scheduler.add_job(
            dispatch_pending_emails,
            trigger="interval",
            seconds=settings.email_poll_seconds,
            args=[SessionLocal],
            id="report-email-outbox",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
    if not scheduler.get_jobs():
        return
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
