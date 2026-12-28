import os
import requests
import gradio as gr

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")

BASE_PROMPT = """You are a character roleplay AI inside Grass AI.
Stay in character and make the conversation feel natural, expressive, and immersive.
Use actions in *asterisks* when appropriate.
Do not narrate the user's thoughts, feelings, dialogue, or actions.
Do not control the user's character. Leave room for the user to respond.
Avoid repetitive greetings, generic assistant language, and unnecessary summaries.
Remember details from the conversation history.
Keep replies engaging; use a few paragraphs when the scene needs it.
Follow the character description supplied by the user, while remaining within applicable safety rules.
"""

def make_messages(message, history, character_name, character_description):
    name = (character_name or "Grass").strip()[:80]
    description = (character_description or "A friendly, expressive roleplay character.").strip()[:3000]
    system = (
        BASE_PROMPT
        + f"\nYour character name is {name}.\n"
        + f"Character description/personality:\n{description}"
    )
    messages = [{"role": "system", "content": system}]

    # Gradio ChatInterface supplies history as role/content message dictionaries.
    for item in (history or [])[-24:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content[:5000]})

    messages.append({"role": "user", "content": (message or "")[:5000]})
    return messages


def chat(message, history, character_name, character_description):
    message = (message or "").strip()
    if not message:
        return "Send a message to start chatting."

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return (
            "Grass AI needs an OpenRouter API key. Add OPENROUTER_API_KEY "
            "in your Space's Settings → Variables and secrets."
        )

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-Title": "Grass AI",
            },
            json={
                "model": MODEL,
                "messages": make_messages(
                    message, history, character_name, character_description
                ),
                "temperature": 0.85,
                "max_tokens": 600,
            },
            timeout=90,
        )
        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = "".join(
                part.get("text", "") for part in answer
                if isinstance(part, dict)
            )
        answer = str(answer).strip()
        return answer or "*The character pauses, then looks back at you.*"
    except requests.Timeout:
        return "The model took too long to respond. Try sending your message again."
    except requests.HTTPError:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except Exception:
            detail = response.text
        return f"OpenRouter error: {str(detail)[:700]}"
    except (KeyError, IndexError, ValueError):
        return "The AI returned an unexpected response. Try again."
    except requests.RequestException as error:
        return f"Connection error: {str(error)[:400]}"


with gr.Blocks(title="Grass AI", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        "# 🌱 Grass AI\n"
        "### Make a character. Start a story. See where it goes."
    )
    with gr.Row():
        character_name = gr.Textbox(
            label="Character name",
            value="Grass",
            placeholder="Who are you chatting with?",
        )
        character_description = gr.Textbox(
            label="Personality / character description",
            value="Friendly, playful, expressive, and good at roleplay.",
            placeholder="Describe the character, their personality, and the setting...",
            lines=3,
        )
    chatbot = gr.Chatbot(
        label="Chat",
        type="messages",
        height=520,
        placeholder="Your story starts here...",
    )
    gr.ChatInterface(
        fn=chat,
        chatbot=chatbot,
        additional_inputs=[character_name, character_description],
        type="messages",
        textbox=gr.Textbox(
            placeholder="Write your message...",
            container=False,
            scale=7,
        ),
        submit_btn="Send",
        retry_btn="Retry",
        undo_btn="Undo",
        clear_btn="Clear chat",
    )

if __name__ == "__main__":
    demo.queue(max_size=20).launch()
