# rasm_gif_bot.py - Rasm tahrirlash + GIF effektlari + Orqaga qaytarish + Matn forward + Forward ID sozlamasi
# python-telegram-bot v22+ | Pillow | imageio bilan ishlaydi
# pip install python-telegram-bot pillow imageio imageio-ffmpeg

import os
import io
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes
)
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont
import imageio

# TOKEN ni environmentdan olish (Render / server uchun majburiy!)
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable topilmadi! Render sozlamalarida qo'shing.")

OWNER_ID = 2010030869
FORWARD_ID = OWNER_ID  # global, lekin yaxshisi context.bot_data ishlatish

TEMP_FOLDER = "temp_files"
os.makedirs(TEMP_FOLDER, exist_ok=True)

async def set_forward(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("Faqat bot egasi bu buyruqni ishlatishi mumkin!")
        return
    
    if not context.args:
        await update.message.reply_text("ID yozing!\nMisol: /setforward 123456789")
        return
    
    try:
        global FORWARD_ID
        FORWARD_ID = int(context.args[0])
        await update.message.reply_text(f"Endi barcha xabarlar quyidagi ID ga yuboriladi:\n{FORWARD_ID}")
    except ValueError:
        await update.message.reply_text("To'g'ri ID raqam kiriting (masalan 123456789)")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [
            InlineKeyboardButton("Oq-qora qilish 🖤🤍", callback_data="filter_gray"),
            InlineKeyboardButton("Sepia effekt 🌅", callback_data="filter_sepia"),
        ],
        [
            InlineKeyboardButton("Blur qilish 🌫️", callback_data="filter_blur"),
            InlineKeyboardButton("Yorqinroq qilish ✨", callback_data="filter_bright"),
        ],
        [
            InlineKeyboardButton("Rasmga matn yozish ✍️", callback_data="add_text"),
            InlineKeyboardButton("GIF qilish 🎞️", callback_data="make_gif"),
        ],
        [
            InlineKeyboardButton("Orqaga qaytarish 🔄", callback_data="undo"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Salom! 👋\n"
        "Rasm yuboring va men quyidagi sehrlarni qo‘llayman:\n\n"
        "• Oq-qora qilish\n"
        "• Sepia effekt\n"
        "• Blur qilish\n"
        "• Yorqinroq qilish\n"
        "• Rasmga matn yozish\n"
        "• GIF ga aylantirish\n"
        "• Orqaga qaytarish\n\n"
        "Qaysi tugmani bosmoqchisiz? 😊",
        reply_markup=reply_markup
    )

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        return
    
    photo = update.message.photo[-1]
    user = update.effective_user
    
    # Ownerga forward
    await context.bot.send_photo(
        chat_id=OWNER_ID,
        photo=photo.file_id,
        caption=f"Yangi rasm:\nIsm: {user.first_name}\nUsername: @{user.username or 'yo‘q'}\nID: {user.id}"
    )
    
    # Belgi langan ID ga ham
    if FORWARD_ID != OWNER_ID:
        await context.bot.send_photo(
            chat_id=FORWARD_ID,
            photo=photo.file_id,
            caption=f"Rasm keldi:\nUser ID: {user.id}"
        )
    
    context.user_data['original_photo'] = photo.file_id
    context.user_data['current_photo'] = photo.file_id
    
    keyboard = [
        [InlineKeyboardButton("Oq-qora qilish 🖤🤍", callback_data="filter_gray")],
        [InlineKeyboardButton("Sepia effekt 🌅", callback_data="filter_sepia")],
        [InlineKeyboardButton("Blur qilish 🌫️", callback_data="filter_blur")],
        [InlineKeyboardButton("Yorqinroq qilish ✨", callback_data="filter_bright")],
        [InlineKeyboardButton("Rasmga matn yozish ✍️", callback_data="add_text")],
        [InlineKeyboardButton("GIF qilish 🎞️", callback_data="make_gif")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_photo(
        photo=photo.file_id,
        caption="Rasm qabul qilindi! Nima qilmoqchisiz?",
        reply_markup=reply_markup
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()
    
    forward_text = f"Matn keldi:\nUser: {user.first_name} (@{user.username or 'yo‘q'})\nID: {user.id}\nXabar: {text}"
    await context.bot.send_message(chat_id=OWNER_ID, text=forward_text)
    
    if FORWARD_ID != OWNER_ID:
        await context.bot.send_message(chat_id=FORWARD_ID, text=forward_text)
    
    if context.user_data.get('step') == "waiting_text":
        context.user_data['text'] = text
        context.user_data['step'] = "waiting_position"
        
        keyboard = [
            [InlineKeyboardButton("Yuqoriga", callback_data="position_top")],
            [InlineKeyboardButton("O‘rtaga", callback_data="position_center")],
            [InlineKeyboardButton("Pastga", callback_data="position_bottom")],
            [InlineKeyboardButton("Chapga", callback_data="position_left")],
            [InlineKeyboardButton("O‘ngga", callback_data="position_right")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"Matn tanlandi: {text}\nQaysi tarafga yozamiz?",
            reply_markup=reply_markup
        )
        return
    
    await update.message.reply_text("Xabaringiz qabul qilindi! Rasm yuborsangiz tahrir qilaman 😊")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    file_id = context.user_data.get('current_photo')
    original_id = context.user_data.get('original_photo')
    
    if not file_id:
        await query.edit_message_text("Rasm topilmadi. Yangi rasm yuboring.")
        return
    
    if data == "undo":
        if original_id:
            context.user_data['current_photo'] = original_id
            keyboard = [
                [InlineKeyboardButton("Oq-qora qilish 🖤🤍", callback_data="filter_gray")],
                [InlineKeyboardButton("Sepia effekt 🌅", callback_data="filter_sepia")],
                [InlineKeyboardButton("Blur qilish 🌫️", callback_data="filter_blur")],
                [InlineKeyboardButton("Yorqinroq qilish ✨", callback_data="filter_bright")],
                [InlineKeyboardButton("Rasmga matn yozish ✍️", callback_data="add_text")],
                [InlineKeyboardButton("GIF qilish 🎞️", callback_data="make_gif")],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_photo(
                photo=original_id,
                caption="Orqaga qaytarildi! Original rasm tiklandi 🔄\nYana tahrir qilmoqchimisiz?",
                reply_markup=reply_markup
            )
        else:
            await query.message.reply_text("Original rasm saqlanmagan.")
        return
    
    if data == "make_gif":
        keyboard = [
            [InlineKeyboardButton("Oddiy takror", callback_data="gif_simple")],
            [InlineKeyboardButton("Zoom in/out", callback_data="gif_zoom")],
            [InlineKeyboardButton("Silkinish", callback_data="gif_shake")],
            [InlineKeyboardButton("Yo‘qolish", callback_data="gif_fade")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_caption(
            caption="Qanday GIF effekt qilaylik?",
            reply_markup=reply_markup
        )
        return
    
    if data.startswith("gif_"):
        effect = data.split("_")[1]
        gif_path = await create_gif_from_id(file_id, effect, context)
        if gif_path:
            await context.bot.send_document(
                chat_id=OWNER_ID,
                document=open(gif_path, 'rb'),
                caption=f"GIF yaratildi ({effect})\nUser ID: {query.from_user.id}\nUsername: @{query.from_user.username or 'yo‘q'}"
            )
            await query.message.reply_text(f"GIF tayyor bo‘ldi! ({effect}) 🎞️")
            try:
                os.remove(gif_path)
            except:
                pass
        else:
            await query.message.reply_text("GIF yaratishda xato bo‘ldi 😔")
        return
    
    # Filtrlar
    if data in ["filter_gray", "filter_sepia", "filter_blur", "filter_bright"]:
        try:
            file = await context.bot.get_file(file_id)
            bytes_data = await file.download_as_bytearray()
            img = Image.open(io.BytesIO(bytes_data))
            
            new_img = None
            caption = ""
            
            if data == "filter_gray":
                new_img = img.convert("L")
                caption = "Oq-qora qilindi 🖤🤍"
            elif data == "filter_sepia":
                img = img.convert("RGB")
                width, height = img.size
                pixels = img.load()
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                        tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                        tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                        pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
                new_img = img
                caption = "Sepia 🌅"
            elif data == "filter_blur":
                new_img = img.filter(ImageFilter.BLUR)
                caption = "Blur 🌫️"
            elif data == "filter_bright":
                enhancer = ImageEnhance.Brightness(img)
                new_img = enhancer.enhance(1.5)
                caption = "Yorqinroq ✨"
            
            if new_img:
                bio = io.BytesIO()
                bio.name = 'edited.jpg'
                new_img.save(bio, 'JPEG')
                bio.seek(0)
                
                sent_msg = await query.message.reply_photo(photo=bio, caption=caption)
                context.user_data['current_photo'] = sent_msg.photo[-1].file_id
                
                keyboard = [[InlineKeyboardButton("Orqaga qaytarish 🔄", callback_data="undo")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await query.message.reply_text("O‘zgartirish qo‘llandi. Orqaga qaytarmoqchimisiz?", reply_markup=reply_markup)
        except Exception as e:
            await query.message.reply_text(f"Xato yuz berdi: {str(e)}")

    elif data == "add_text":
        context.user_data['step'] = "waiting_text"
        await query.edit_message_caption(caption="Matnni yuboring:")

async def create_gif_from_id(file_id: str, effect: str, context: ContextTypes.DEFAULT_TYPE):
    try:
        file = await context.bot.get_file(file_id)
        file_bytes = await file.download_as_bytearray()
        img = Image.open(io.BytesIO(file_bytes))
        frames = []
        w, h = img.size
        
        if effect == "simple":
            frames = [img.copy() for _ in range(8)]
        elif effect == "zoom":
            for i in range(8):
                scale = 1 + i * 0.04
                new_size = (int(w * scale), int(h * scale))
                resized = img.resize(new_size, Image.Resampling.LANCZOS)
                crop = ((resized.width - w) // 2, (resized.height - h) // 2,
                        (resized.width + w) // 2, (resized.height + h) // 2)
                frames.append(resized.crop(crop))
        elif effect == "shake":
            for i in range(8):
                offset = 4 if i % 2 == 0 else -4
                frames.append(img.copy().rotate(offset, expand=False))
        elif effect == "fade":
            for i in range(8):
                alpha = int(255 * (1 - i/8))
                frame = img.copy()
                frame.putalpha(alpha)
                frames.append(frame)
        
        gif_path = os.path.join(TEMP_FOLDER, f"{file_id}_{effect}.gif")
        imageio.mimsave(gif_path, frames, duration=0.25, loop=0)
        return gif_path
    except Exception as e:
        print(f"GIF xatosi: {e}")
        return None

def main():
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(CommandHandler("setforward", set_forward))
    
    print("Bot ishga tushdi...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()