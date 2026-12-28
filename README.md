---
title: Grass AI
emoji: 🌱
colorFrom: green
colorTo: lime
sdk: gradio
sdk_version: 6.30.0
python_version: "3.12"
app_file: app.py
pinned: false
license: mit
---

# 🌱 Grass AI

A character-focused AI roleplay chatbot powered by OpenRouter.

## Features

- Character name and personality/description fields
- Conversation history sent with each message
- Roleplay-oriented system prompt
- OpenRouter's free model router by default

## Run locally

1. Install Python 3.10 or newer.
2. Install dependencies: `pip install -r requirements.txt`
3. Set your OpenRouter key as an environment variable:
   - Windows PowerShell: `$env:OPENROUTER_API_KEY="your-key"`
   - macOS/Linux: `export OPENROUTER_API_KEY="your-key"`
4. Start the app: `python app.py`

Get an API key at https://openrouter.ai/keys.

## Deploy to Hugging Face Spaces

1. Create a **Gradio** Space and upload these files.
2. Open the Space **Settings → Variables and secrets**.
3. Add a secret named `OPENROUTER_API_KEY` with your OpenRouter key.
4. The Space will install `requirements.txt` and launch `app.py`.

The default model is `openrouter/free`. You can change it by setting an `OPENROUTER_MODEL` environment variable. Free models can have rate limits and availability may change.

**Security:** Never put your API key in source code, a public GitHub file, or frontend JavaScript. Store it as a deployment secret.
