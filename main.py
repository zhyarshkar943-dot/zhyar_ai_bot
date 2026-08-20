import logging
import os
import subprocess
import webbrowser
import threading
from pathlib import Path
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from google import genai
from google.genai import types
from gtts import gTTS
import pygame
from flask import Flask, render_template_string
from flask_socketio import SocketIO

TELEGRAM_TOKEN = "8865937066:AAGMNzPzpmBxceWJ_DwrKxLnETjKxfnvEE8"
GEMINI_API_KEY = "AQ.Ab8RN6IX8FuXxDJ4rx9nxhylPuqUJZhRyZOKjHcuioXz-MLGVw"

client = genai.Client(api_key=GEMINI_API_KEY)
pygame.mixer.init()

app_flask = Flask(__name__)
socketio = SocketIO(app_flask, cors_allowed_origins="*")

@app_flask.route('/')
def index():
    with open("dashboard.html", "r", encoding="utf-8") as f:
        return render_template_string(f.read())

def run_server():
    socketio.run(app_flask, port=5000, log_output=False)

def speak(text: str):
    try:
        tts = gTTS(text=text, lang='ar')
        filename = "response.mp3"
        tts.save(filename)
        pygame.mixer.music.load(filename)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
        pygame.mixer.music.unload()
        if os.path.exists(filename):
            os.remove(filename)
    except Exception as e:
        logging.error(f"Voice error: {e}")

def run_system_command(command: str) -> str:
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=15)
        output = result.stdout or result.stderr
        return output if output else "فەرمانەکە ئەنجام درا."
    except Exception as e:
        return f"هەڵە: {str(e)}"

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    try:
        response = client.models.generate_content(
            model='gemini-3.6-flash',
            contents=user_text,
            config=types.GenerateContentConfig(
                tools=[run_system_command],
                system_instruction="You are a personal AI Command Center agent. Always reply ONLY in Sorani Kurdish (سۆرانی). Keep your answers direct and brief."
            )
        )
        reply_text = response.text

        if response.function_calls:
            for call in response.function_calls:
                if call.name == "run_system_command":
                    cmd = call.args.get("command")
                    cmd_result = run_system_command(cmd)
                    final_response = client.models.generate_content(
                        model='gemini-3.6-flash',
                        contents=f"ئەنجامی فەرمانی '{cmd}':\n{cmd_result}\nپوختەیەکی زۆر کورت بە کوردی بڵێ."
                    )
                    reply_text = final_response.text

        # ناردنی دەق بۆ سەر شاشەی وێب
        socketio.emit('update_text', {'text': reply_text})
        await update.message.reply_text(reply_text)
        speak(reply_text)

    except Exception as e:
        logging.error(e)
        await update.message.reply_text(f"هەڵە: {e}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    webbrowser.open("http://127.0.0.1:5000")
    msg = "سڵاو! سەنتەری کۆنترۆڵ بە زیندوویی پەیوەست کرا."
    socketio.emit('update_text', {'text': msg})
    await update.message.reply_text(msg)
    speak(msg)

if __name__ == '__main__':
    threading.Thread(target=run_server, daemon=True).start()
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    print("Live AI Command Center running...")
    app.run_polling()