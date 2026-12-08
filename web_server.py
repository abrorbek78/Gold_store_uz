import os
from datetime import datetime
from aiohttp import web
from aiogram import Bot

from config import TZ
from database import add_order, get_order_by_id
from reports_service import create_excel_report, create_pdf_report, send_reports_everywhere

os.makedirs("webapp/images", exist_ok=True)

def create_web_app(bot: Bot):
    app = web.Application()

    async def index_handler(request):
       return web.FileResponse("index.html")

    async def order_handler(request):
        data = await request.json()
        now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
        op_type = "ОПЛАТА" if data["action"] == "buy" else "БРОНЬ"

        order_id = add_order(
            op_type=op_type,
            item_ref=data["ref"],
            item_name=data["name"],
            price_uzs=int(data["price"]),
            payment_method=data["method"],
            customer_name=data["customer_name"],
            phone=data["phone"],
            tg_username="Сайт (Web)",
            lang=data.get("lang", "ru"),
            created_at=now_str,
        )
        row = get_order_by_id(order_id)

        prefix = "Oplata" if op_type == "ОПЛАТА" else "Bron"
        xlsx_p = f"reports/{prefix}_{order_id}.xlsx"
        pdf_p = f"reports/{prefix}_{order_id}.pdf"
        create_excel_report([row], xlsx_p)
        create_pdf_report([row], f"{op_type} #{order_id}", pdf_p)

        icon = "✅" if op_type == "ОПЛАТА" else "⏳"
        caption = (
            f"{icon} НОВАЯ ЗАЯВКА С САЙТА ({op_type}) #{order_id}\n"
            f"Изделие: {data['name']} ({data['ref']})\n"
            f"Сумма: {int(data['price']):,} UZS ({data['method']})\n"
            f"Клиент: {data['customer_name']} ({data['phone']})"
        )
        await send_reports_everywhere(bot, xlsx_p, pdf_p, caption, f"GOLD STORE UZ: {op_type} #{order_id}")
        return web.json_response({"status": "ok", "order_id": order_id})

    app.router.add_get("/", index_handler)
    app.router.add_post("/api/order", order_handler)
    app.router.add_static("/images/", path=".", show_index=False)
    app.router.add_static("/", path=".", show_index=False)
