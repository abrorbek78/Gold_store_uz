import os
from datetime import datetime
from aiogram import Bot, F, Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    LabeledPrice,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)

from config import CLICK_TOKEN, PAYME_TOKEN, SITE_URL, TZ, WEBAPP_URL
from database import add_order, add_to_cart, clear_cart, get_cart, get_order_by_id, get_user_lang, set_user_lang
from reports_service import create_excel_report, create_pdf_report, send_reports_everywhere
from texts import CATALOG, TEXTS

router = Router()

class OrderState(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_payment = State()

def build_order_summary(user_id: int, ref: str):
    if ref == "CART":
        items = get_cart(user_id)
        names, total = [], 0
        for r, qty in items:
            it = CATALOG.get(r)
            if it:
                names.append(f"{it['name']} x{qty}")
                total += it["price"] * qty
        return ", ".join(names), total
    it = CATALOG[ref]
    return it["name"], it["price"]

@router.message(CommandStart())
async def cmd_start(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="O'zbekcha", callback_data="lang_uz"),
        InlineKeyboardButton(text="Русский", callback_data="lang_ru"),
        InlineKeyboardButton(text="English", callback_data="lang_en"),
    ]])
    await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=kb)

@router.callback_query(F.data.startswith("lang_"))
async def set_language(call: types.CallbackQuery):
    lang = call.data.split("_")[1]
    set_user_lang(call.from_user.id, lang)
    t = TEXTS[lang]

    buttons = [[InlineKeyboardButton(text=t["btn_site"], url=SITE_URL)]]
    if WEBAPP_URL.startswith("https://") and "ваш-домен" not in WEBAPP_URL:
        buttons.append([InlineKeyboardButton(text=t["btn_webapp"], web_app=WebAppInfo(url=WEBAPP_URL))])
    buttons.append([InlineKeyboardButton(text=t["btn_catalog"], callback_data="open_catalog")])
    buttons.append([InlineKeyboardButton(text=t["btn_cart"], callback_data="open_cart")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await call.message.answer(t["welcome"], parse_mode="HTML", reply_markup=kb)
    await call.answer()

@router.callback_query(F.data == "open_catalog")
async def open_catalog(call: types.CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    t = TEXTS[lang]
    for ref, item in CATALOG.items():
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t["btn_add_cart"], callback_data=f"cart_add_{ref}")],
            [
                InlineKeyboardButton(text=t["btn_buy"], callback_data=f"act_buy_{ref}"),
                InlineKeyboardButton(text=t["btn_book"], callback_data=f"act_book_{ref}"),
            ]
        ])
        caption = f"<b>{item['name']}</b>\nАртикул: <code>{ref}</code>\nЦена: <b>{item['price']:,} UZS</b>"
        if item.get("img") and os.path.exists(item["img"]):
            await call.message.answer_photo(photo=types.FSInputFile(item["img"]), caption=caption, parse_mode="HTML", reply_markup=kb)
        else:
            await call.message.answer(caption, parse_mode="HTML", reply_markup=kb)
    await call.answer()

@router.callback_query(F.data.startswith("cart_add_"))
async def handle_add_cart(call: types.CallbackQuery):
    ref = call.data.split("_")[2]
    add_to_cart(call.from_user.id, ref, 1)
    await call.answer("✅ Добавлено в корзину!", show_alert=False)

@router.callback_query(F.data == "open_cart")
async def open_cart(call: types.CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    t = TEXTS[lang]
    items = get_cart(call.from_user.id)

    if not items:
        await call.message.answer(t["cart_empty"])
        await call.answer()
        return
    lines = ["<b>🛒 Ваша корзина GOLD STORE UZ:</b>\n"]
    total = 0
    kb_rows = []

    for ref, qty in items:
        item = CATALOG.get(ref)
        if not item:
            continue
        subtotal = item["price"] * qty
        total += subtotal
        lines.append(f"• <b>{item['name']}</b> ({ref}) — {qty} шт. × {item['price']:,} = <b>{subtotal:,} UZS</b>")
        kb_rows.append([
            InlineKeyboardButton(text=f"➖ {ref}", callback_data=f"cart_dec_{ref}"),
            InlineKeyboardButton(text=f"{qty} шт.", callback_data="noop"),
            InlineKeyboardButton(text=f"➕ {ref}", callback_data=f"cart_inc_{ref}"),
        ])

    lines.append(f"\n💰 <b>Итого: {total:,} UZS</b>")
    kb_rows.append([
        InlineKeyboardButton(text=t["btn_buy"], callback_data="act_buy_CART"),
        InlineKeyboardButton(text=t["btn_book"], callback_data="act_book_CART"),
    ])
    kb_rows.append([InlineKeyboardButton(text=t["cart_clear"], callback_data="cart_clear")])

    await call.message.answer("\n".join(lines), parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
    await call.answer()

@router.callback_query(F.data.startswith("cart_inc_"))
async def cart_inc(call: types.CallbackQuery):
    ref = call.data.split("_")[2]
    add_to_cart(call.from_user.id, ref, 1)
    await call.message.delete()
    await open_cart(call)

@router.callback_query(F.data.startswith("cart_dec_"))
async def cart_dec(call: types.CallbackQuery):
    ref = call.data.split("_")[2]
    add_to_cart(call.from_user.id, ref, -1)
    await call.message.delete()
    await open_cart(call)

@router.callback_query(F.data == "cart_clear")
async def cart_clear_handler(call: types.CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    clear_cart(call.from_user.id)
    await call.message.edit_text(TEXTS[lang]["cart_empty"])
    await call.answer()

@router.callback_query(F.data == "noop")
async def noop_handler(call: types.CallbackQuery):
    await call.answer()

@router.callback_query(F.data.startswith("act_"))
async def start_action(call: types.CallbackQuery, state: FSMContext):
    _, action, ref = call.data.split("_")
    lang = get_user_lang(call.from_user.id)
    await state.update_data(action=action, ref=ref)
    await state.set_state(OrderState.waiting_name)
    await call.message.answer(TEXTS[lang]["ask_name"])
    await call.answer()

@router.message(OrderState.waiting_name)
async def get_name(message: types.Message, state: FSMContext):
    lang = get_user_lang(message.from_user.id)
    await state.update_data(customer_name=message.text.strip())
    await state.set_state(OrderState.waiting_phone)
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=TEXTS[lang]["share_phone"], request_contact=True)]], resize_keyboard=True, one_time_keyboard=True)
    await message.answer(TEXTS[lang]["ask_phone"], reply_markup=kb)

@router.message(OrderState.waiting_phone)
async def get_phone(message: types.Message, state: FSMContext, bot: Bot):
    lang = get_user_lang(message.from_user.id)
    phone = message.contact.phone_number if message.contact else message.text.strip()
    data = await state.get_data()
    item_name, total_price = build_order_summary(message.from_user.id, data["ref"])

    if data["action"] == "book":
        now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
        username = f"@{message.from_user.username}" if message.from_user.username else str(message.from_user.id)
        order_id = add_order("БРОНЬ", data["ref"], item_name, total_price, "Бронь", data["customer_name"], phone, username, lang, now_str)
        row = get_order_by_id(order_id)

        xlsx_p = f"reports/Bron_{order_id}.xlsx"
        pdf_p = f"reports/Bron_{order_id}.pdf"
        create_excel_report([row], xlsx_p)
        create_pdf_report([row], f"Reservation #{order_id}", pdf_p)

        if data["ref"] == "CART":
            clear_cart(message.from_user.id)
        await message.answer(TEXTS[lang]["book_done"].format(item=item_name), parse_mode="HTML", reply_markup=ReplyKeyboardRemove())
        await send_reports_everywhere(
            bot, xlsx_p, pdf_p,
        f"НОВАЯ БРОНЬ #{order_id}\nИзделие: {item_name} ({data['ref']})\nСумма: {total_price:,} UZS\nКлиент: {data['customer_name']} ({phone})",
        f"GOLD STORE UZ: Новая бронь #{order_id}",
        )
        await state.clear()
        return

    await state.update_data(phone=phone)
    await state.set_state(OrderState.waiting_payment)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Payme", callback_data="pay_Payme"),
        InlineKeyboardButton(text="Click", callback_data="pay_Click"),
    ]])
    await message.answer(TEXTS[lang]["choose_pay"], reply_markup=ReplyKeyboardRemove())
    await message.answer("Payme / Click:", reply_markup=kb)

@router.callback_query(OrderState.waiting_payment, F.data.startswith("pay_"))
async def send_invoice(call: types.CallbackQuery, state: FSMContext, bot: Bot):
    provider = call.data.split("_")[1]
    data = await state.get_data()
    item_name, total_price = build_order_summary(call.from_user.id, data["ref"])
    token = PAYME_TOKEN if provider == "Payme" else CLICK_TOKEN

    await state.update_data(provider=provider)
    await bot.send_invoice(
        chat_id=call.from_user.id,
        title=item_name[:32],
        description=f"GOLD STORE UZ | {item_name}"[:255],
        payload=f"{data['ref']}_{provider}",
        provider_token=token,
        currency="UZS",
        prices=[LabeledPrice(label=item_name[:32], amount=total_price * 100)],
    )
    await call.answer()

@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery, bot: Bot):
    await bot.answer_pre_checkout_query(query.id, ok=True)

@router.message(F.successful_payment)
async def successful_payment(message: types.Message, state: FSMContext, bot: Bot):
    await state.clear()
