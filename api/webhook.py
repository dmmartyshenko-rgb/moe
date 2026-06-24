"""
Telegram webhook handler for Vercel.
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler
from typing import Optional


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
TELEGRAM_API_URL = "https://api.telegram.org"


def _load_profiles() -> dict:
    root = os.path.dirname(os.path.dirname(__file__))
    profiles_path = os.path.join(root, "profiles.json")
    try:
        with open(profiles_path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def _load_style_examples() -> str:
    root = os.path.dirname(os.path.dirname(__file__))
    examples_path = os.path.join(root, "style_examples.txt")
    if not os.path.exists(examples_path):
        return ""
    try:
        with open(examples_path, "r", encoding="utf-8") as handle:
            content = handle.read().strip()
            return content
    except Exception:
        return ""


def _parse_client_tag(text: str, profiles: dict) -> tuple:
    if not text:
        return None, ""
    raw = text.strip()
    if not raw:
        return None, ""

    lines = raw.splitlines()
    first_line = lines[0].strip()

    if first_line.startswith("/"):
        token = first_line[1:].split()[0].strip().lower()
        if token in ("new", "noprof", "безпрофиля", "без_профиля"):
            remainder = " ".join(first_line.split()[1:]).strip()
            body = remainder if remainder else "\n".join(lines[1:]).strip()
            return None, body
        if token in ("emotion", "emo"):
            remainder = " ".join(first_line.split()[1:]).strip()
            body = remainder if remainder else "\n".join(lines[1:]).strip()
            return "__emotion__", body
        if token in profiles:
            remainder = " ".join(first_line.split()[1:]).strip()
            body = remainder if remainder else "\n".join(lines[1:]).strip()
            return token, body

    lowered = first_line.lower()
    if lowered.startswith("client:") or lowered.startswith("client="):
        token = lowered.split("client", 1)[1].lstrip(":=").strip().split()[0]
        if token in profiles:
            body = "\n".join(lines[1:]).strip()
            return token, body

    return None, raw


def _extract_emotion_insights(text: str) -> str:
    if not text:
        return ""
    lowered = text.lower()
    signals = {
        "тревога": ["тревог", "страх", "боюс", "паник", "пережива", "напряж"],
        "грусть": ["груст", "тос", "пуст", "одиноч", "слез", "печал"],
        "злость": ["злю", "раздраж", "бесит", "ярост", "гнев"],
        "усталость": ["устал", "выгор", "нет сил", "изнемож"],
        "надежда": ["наде", "получит", "верю", "хочу"],
        "радость": ["рад", "счаст", "вдохнов", "доволен"],
    }
    scores = {}
    for label, keys in signals.items():
        scores[label] = sum(1 for k in keys if k in lowered)

    total = sum(scores.values())
    if total == 0:
        return "Эмоциональные маркеры не выделены."

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    top = [f"{label}: {count}" for label, count in ranked if count > 0][:3]
    return "Выделены маркеры: " + ", ".join(top)


def _build_prompt(message_text: str, profile: Optional[dict], style_examples: str) -> list:
    owner_name = os.getenv("OWNER_NAME", "Автор")
    tone_hint = os.getenv("DEFAULT_TONE", "мягкий, эмпатичный, без резких советов")
    style_block = style_examples.strip()
    profile_text = ""
    if profile:
        profile_text = (
            f"Имя: {profile.get('display_name', '')}\n"
            f"Сводка: {profile.get('summary', '')}\n"
            f"Темы: {', '.join(profile.get('themes', []))}\n"
            f"Метафоры: {', '.join(profile.get('metaphors', []))}"
        )

    system_prompt = (
        "Ты - помощник-посредник смыслов. "
        f"Пиши от лица {owner_name}. "
        f"Тон: {tone_hint}. "
        "Нужны два варианта ответа. "
        "Не используй сухие советы, избегай клише. "
        "Если профиль не дан, отвечай только по сообщению. "
        "Формат вывода строго JSON с ключами: reply_a, reply_b, insights."
    )

    user_parts = [
        f"Сообщение собеседника:\n{message_text}",
    ]
    if profile_text:
        user_parts.append(f"Профиль собеседника:\n{profile_text}")
    if style_block:
        user_parts.append(f"Примеры моего стиля:\n{style_block}")

    user_prompt = "\n\n".join(user_parts)

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]


def _call_groq(messages: list) -> dict:
    api_key = os.getenv("GROQ_API_KEY", "")
    model = os.getenv("GROQ_MODEL", "llama3-70b-8192")
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 800
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        GROQ_API_URL,
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body)


def _send_telegram(chat_id: int, text: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        return
    url = f"{TELEGRAM_API_URL}/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        urllib.request.urlopen(req, timeout=20)
    except Exception:
        pass


def _format_reply(parsed: dict, profile_name: Optional[str], emotion_insights: str = "") -> str:
    reply_a = parsed.get("reply_a", "").strip()
    reply_b = parsed.get("reply_b", "").strip()
    insights = parsed.get("insights", "").strip()
    header = "Ответы готовы."
    if profile_name:
        header = f"Ответы готовы (профиль: {profile_name})."
    parts = [
        header,
        "",
        "Вариант A:",
        reply_a or "(пусто)",
        "",
        "Вариант B:",
        reply_b or "(пусто)",
    ]
    if insights:
        parts.extend(["", "Инсайты:", insights])
    if emotion_insights:
        parts.extend(["", "Эмоции:", emotion_insights])
    return "\n".join(parts)[:3800]


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok"}).encode())

    def do_POST(self):
        webhook_secret = os.getenv("WEBHOOK_SECRET", "")
        if webhook_secret:
            provided = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if provided != webhook_secret:
                self.send_response(403)
                self.end_headers()
                return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        try:
            update = json.loads(body)
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            return

        token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        api_key = os.getenv("GROQ_API_KEY", "")
        if not token or not api_key:
            self.send_response(500)
            self.end_headers()
            return

        message = update.get("message") or update.get("edited_message")
        if not message:
            self.send_response(200)
            self.end_headers()
            return

        chat = message.get("chat", {})
        chat_id = chat.get("id")
        text = message.get("text") or ""

        if not chat_id or not text:
            self.send_response(200)
            self.end_headers()
            return

        profiles = _load_profiles()
        if text.strip().lower() in ("/start", "/help"):
            help_text = (
                "Отправь сообщение с тегом клиента. Примеры:\n"
                "/anna Привет, мне сейчас тяжело...\n"
                "/mark\nТекст сообщения\n\n"
                "Без профиля: /new или /noprof\n"
                "Режим эмоций: /emotion Текст сообщения\n"
                "Список профилей: /clients"
            )
            _send_telegram(chat_id, help_text)
            self.send_response(200)
            self.end_headers()
            return

        if text.strip().lower() == "/clients":
            keys = ", ".join(sorted(profiles.keys())) or "нет профилей"
            _send_telegram(chat_id, f"Доступные профили: {keys}")
            self.send_response(200)
            self.end_headers()
            return

        profile_key, message_text = _parse_client_tag(text, profiles)
        if not message_text:
            _send_telegram(chat_id, "Пришли текст сообщения для ответа.")
            self.send_response(200)
            self.end_headers()
            return

        include_emotions = profile_key == "__emotion__"
        profile = profiles.get(profile_key) if profile_key and not include_emotions else None
        style_examples = _load_style_examples()
        messages = _build_prompt(message_text, profile, style_examples)

        try:
            response = _call_groq(messages)
            content = response["choices"][0]["message"]["content"]
            try:
                parsed = json.loads(content)
                emotion_insights = _extract_emotion_insights(message_text) if include_emotions else ""
                reply = _format_reply(
                    parsed,
                    profile.get("display_name") if profile else None,
                    emotion_insights
                )
            except Exception:
                reply = content[:3800]
            _send_telegram(chat_id, reply)
        except Exception:
            _send_telegram(chat_id, "Не удалось получить ответ. Попробуй еще раз.")

        self.send_response(200)
        self.end_headers()
