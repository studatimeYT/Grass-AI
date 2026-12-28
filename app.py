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
Keep replies engaging and immersive.
Follow the character description supplied by the user, while remaining within applicable safety rules.
"""


def make_messages(
    message, history, character_name, character_description,
    scene_title, scene_setting, scene_opening
):
    name = (character_name or "Grass").strip()[:80]
    description = (
        character_description or "A friendly, expressive roleplay character."
    ).strip()[:3000]

    scene_title = (scene_title or "").strip()[:120]
    scene_setting = (scene_setting or "").strip()[:3000]
    scene_opening = (scene_opening or "").strip()[:3000]

    system = (
        BASE_PROMPT
        + f"\nYour character name is {name}.\n"
        + f"Character description/personality:\n{description}"
    )

    if scene_title or scene_setting or scene_opening:
        system += (
            "\n\nCURRENT ROLEPLAY SCENE"
            + (f"\nScene title: {scene_title}" if scene_title else "")
            + (f"\nSetting and situation:\n{scene_setting}" if scene_setting else "")
            + (f"\nOpening scene:\n{scene_opening}" if scene_opening else "")
            + "\nTreat this scene as the current story situation. Stay consistent with it. "
              "If this is the first reply, continue naturally from the opening scene. "
              "Never decide the user's actions, thoughts, feelings, or dialogue."
        )

    messages = [{"role": "system", "content": system}]

    for item in (history or [])[-24:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content[:5000]})

    messages.append({"role": "user", "content": (message or "")[:5000]})
    return messages


def chat(
    message, history, character_name, character_description,
    scene_title, scene_setting, scene_opening
):
    message = (message or "").strip()
    if not message:
        return "Send a message to start chatting."

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return (
            "Grass AI is missing its OpenRouter key. Add OPENROUTER_API_KEY "
            "in the Render service environment variables."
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
                    message, history, character_name, character_description,
                    scene_title, scene_setting, scene_opening
                ),
                "temperature": 0.85,
                "max_tokens": 900,
            },
            timeout=90,
        )
        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"]

        if isinstance(answer, list):
            answer = "".join(
                part.get("text", "")
                for part in answer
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


with gr.Blocks(title="Grass AI") as demo:
    gr.Markdown(
        "# 🌱 Grass AI\n"
        "### Make a character. Choose a scene. Start a story."
    )

    with gr.Accordion("Character", open=True):
        with gr.Row():
            character_name = gr.Textbox(
                label="Character name",
                value="Grass",
                placeholder="Who are you chatting with?",
            )
            character_description = gr.Textbox(
                label="Personality / character description",
                value="Friendly, playful, expressive, and good at roleplay.",
                placeholder="Describe the character and their personality...",
                lines=3,
            )

    with gr.Accordion("🎬 Scene setup", open=True):
        scene_title = gr.Textbox(
            label="Scene title",
            placeholder="e.g. Lost in the Hotel",
        )
        scene_setting = gr.Textbox(
            label="Setting and situation",
            placeholder="Where does the scene take place? What is happening?",
            lines=4,
        )
        scene_opening = gr.Textbox(
            label="Opening scene",
            placeholder="Write the opening narration or the first thing the character says...",
            lines=4,
        )
        gr.Markdown(
            "Fill in the scene before chatting. Leave these fields empty for a normal roleplay."
        )

    chatbot = gr.Chatbot(
        label="Chat",
        height=520,
        placeholder="Your story starts here...",
    )

    gr.ChatInterface(
        fn=chat,
        chatbot=chatbot,
        additional_inputs=[
            character_name,
            character_description,
            scene_title,
            scene_setting,
            scene_opening,
        ],
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    demo.queue(max_size=20).launch(
        server_name="0.0.0.0",
        server_port=port,
        theme=gr.themes.Soft(),
        show_error=True,
    )
