import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.core.config import settings
from app.services.imap_worker import process_unseen
scheduler=AsyncIOScheduler()
def start_scheduler():
    if settings.imap_host: scheduler.add_job(lambda: asyncio.create_task(process_unseen()),"interval",seconds=max(30,settings.imap_poll_seconds),id="imap-payments",replace_existing=True)
    scheduler.start()
def stop_scheduler():
    if scheduler.running: scheduler.shutdown(wait=False)
