# MoE Telegram Reply Assistant

Telegram webhook bot that drafts empathetic replies in your voice. Uses Groq for fast, free Llama 3 inference. Stateless by design: you tag the client in each request.

## What it does
- Generates two reply options + brief insights.
- Uses optional profile context from `profiles.json`.
- Uses your style examples from `style_examples.txt`.

## Commands
- `/help` - usage examples
- `/clients` - list available profiles
- `/emotion` - reply + emotion insights (heuristic)

## Usage format
- With profile:
  - `/anna Привет, мне сейчас тяжело...`
  - `/mark` then next line with message text
- Without profile:
  - `/new Текст сообщения`
  - `/noprof Текст сообщения`
- With emotion insights:
  - `/emotion Текст сообщения`

## Environment variables (Vercel)
- `TELEGRAM_BOT_TOKEN`
- `GROQ_API_KEY`
- `GROQ_MODEL` (default `llama3-70b-8192`)
- `OWNER_NAME` (optional)
- `DEFAULT_TONE` (optional)

## Local run (quick test)
This is a webhook bot, so local polling is not included. Use a tunnel (ngrok) if needed.

## Deploy to Vercel
1. Push this repo to GitHub.
2. In Vercel: New Project → Import repo.
3. Set env vars above.
4. Deploy.

## Set Telegram webhook
After deploy, set webhook to your Vercel URL:

```
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook?url=https://<your-vercel-domain>/api/webhook
```

## Profiles
Edit `profiles.json` to add clients. Keys are tags used in Telegram commands.

## Style examples
Edit `style_examples.txt` and add 5-10 of your real replies.
# moe
