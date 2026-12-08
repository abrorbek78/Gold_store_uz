import os
import asyncio 
from aiohttp import web
from aiogram import Bot, Dispatcher
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN, TZ
from database import init_db
from handlers import router
from reports_service import scheduled_summary_report
from web_server import create_web_app

async def main():
    init_db()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    scheduler = AsyncIOScheduler(timezone=TZ)
    scheduler.add_job(scheduled_summary_report, "cron", hour="8,14,20", minute=0, args=[bot])
    scheduler.start()

    app = create_web_app(bot)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    print("BOT AND WEBSITE GOLD STORE UZ RUNNING ON http://localhost:8080")
    await dp.start_polling(bot)

if __name__== "__main__":
    asyncio.run(main())
