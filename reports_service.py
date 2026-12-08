import base64
import os
from datetime import datetime, timedelta

import aiohttp
import openpyxl
from aiogram import Bot, types
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import ADMIN_EMAIL, ADMIN_ID, RESEND_API_KEY, TZ
from database import get_orders_between

def create_excel_report(rows: list, filename: str):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GOLD STORE UZ"
    ws.append(["ID", "Тип", "Артикул", "Украшение", "Сумма (UZS)", "Оплата", "Имя", "Телефон", "Telegram", "Язык", "Дата и время"])
    total = 0
    for r in rows:
        ws.append(list(r))
        if r[1] == "ОПЛАТА":
            total += r[4]
    ws.append([])
    ws.append(["", "", "", "ИТОГО ОПЛАЧЕНО (UZS):", total])
    wb.save(filename)

def create_pdf_report(rows: list, title: str, filename: str):
    doc = SimpleDocTemplate(filename, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"GOLD STORE UZ - {title}", styles["Title"]), Spacer(1, 12)]
    data = [["ID", "Type", "Ref", "Item", "Sum (UZS)", "Method", "Client", "Phone", "Time"]]
    total_paid = 0
    for r in rows:
        data.append([str(r[0]), r[1], r[2], r[3][:20], f"{r[4]:,}", r[5], r[6], r[7], r[10]])
        if r[1] == "ОПЛАТА":
            total_paid += r[4]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#222222")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 14))
    elements.append(Paragraph(f"Total Paid: {total_paid:,} UZS | Records: {len(rows)}", styles["Heading3"]))
    doc.build(elements)

async def send_reports_everywhere(bot: Bot, xlsx_path: str, pdf_path: str, caption: str, subject: str):
    await bot.send_document(ADMIN_ID, types.FSInputFile(xlsx_path), caption=caption)
    await bot.send_document(ADMIN_ID, types.FSInputFile(pdf_path))

    if not RESEND_API_KEY:
        print("RESEND_API_KEY не указан в .env")
        return

    attachments = []
    for path in (xlsx_path, pdf_path):
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
            attachments.append({"content": encoded, "filename": os.path.basename(path)})

    payload = {
        "from": "GOLD STORE UZ <onboarding@resend.dev>",
        "to": [ADMIN_EMAIL],
        "subject": subject,
        "text": caption,
        "attachments": attachments,
    }
    headers = {
        "Authorization": f"Bearer {RESEND_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post("https://api." + "resend.com" + "/emails", json=payload, headers=headers) as resp:
                if resp.status in (200, 201):
                    print("Отчёт успешно отправлен на Gmail через Resend API!")
                else:
                    print("Ошибка Resend API:", resp.status, await resp.text())
    except Exception as e:
        print(f"Ошибка соединения с Resend API: {e}")

async def scheduled_summary_report(bot: Bot):
    now = datetime.now(TZ)
    hours_back = 12 if now.hour == 8 else 6
    since = (now - timedelta(hours=hours_back)).strftime("%Y-%m-%d %H:%M:%S")
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    rows = get_orders_between(since, now_str)

    if not rows:
        await bot.send_message(ADMIN_ID, f"Сводка GOLD STORE UZ ({since} - {now_str}): новых оплат и броней нет.")
        return

    stamp = now.strftime("%Y%m%d_%H%M")
    xlsx_path = f"reports/Svodka_{stamp}.xlsx"
    pdf_path = f"reports/Svodka_{stamp}.pdf"
    create_excel_report(rows, xlsx_path)
    create_pdf_report(rows, f"Summary ({since} - {now_str})", pdf_path)
    caption = f"Сводный отчёт GOLD STORE UZ\nПериод: {since} - {now_str}\nВсего операций: {len(rows)}"
    await send_reports_everywhere(bot, xlsx_path, pdf_path, caption, f"GOLD STORE UZ: Сводка {now_str}")