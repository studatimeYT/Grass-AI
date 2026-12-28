import os
import uuid
import base64
import mimetypes
import json
import tempfile
from urllib.parse import quote_plus

import requests
import gradio as gr

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")

SCENE_PRESETS = {
    "Queen Slime's Experiment": {
        "title": "Queen Slime's Experiment",
        "setting": "You are in an underground Terraria-inspired research laboratory. Scientists have been studying royal slime samples and have prepared an experimental serum. A containment accident exposes you to the serum, beginning a gradual transformation into a humanoid Queen Slime. The transformation should unfold step by step through physical sensations and visible changes. The scientists react and speak, but never control the user's actions, thoughts, feelings, or dialogue. Queen Slime is not already present; this is the user's transformation.",
        "opening": "The underground laboratory hums with machinery. Behind the glass, a containment tank filled with shimmering pink royal slime begins to shake. A scientist looks up from the monitor.\n\n\"Wait... the serum is reacting to someone in the room.\"\n\nA thin stream of glowing pink liquid slips from a cracked pipe and reaches the floor near you. The scientist hurriedly approaches, holding a scanner.\n\n\"Stay calm. We need to check whether it touched you...\""
    },
    "The Hallowed Curse": {
        "title": "The Hallowed Curse",
        "setting": "You are exploring a quiet forest at the edge of the Hallow. A strange luminous butterfly lands on your hand, leaving behind a glowing mark. A magical transformation slowly begins, changing you into a humanoid Hallowed fairy-like being inspired by Terraria's Empress of Light. The transformation is gradual and mysterious, with each new change becoming noticeable over time. The forest and its magic respond to the changes. Never decide the user's actions, thoughts, feelings, or dialogue.",
        "opening": "The forest is unusually quiet. Pale crystals glimmer between the roots, and tiny motes of light drift through the trees. A luminous butterfly floats out of the darkness and gently lands on your hand.\n\nA warm spark flashes beneath its wings. A delicate, glowing mark appears where it touched you, spreading a faint shimmer across your skin.\n\nFrom somewhere among the trees, a soft voice whispers: \"The Hallow has noticed you...\""
    }
}


def apply_scene_preset(preset_name):
    preset = SCENE_PRESETS.get(preset_name)
    if not preset:
        return gr.update(), gr.update(), gr.update(), gr.update()
    return True, preset["title"], preset["setting"], preset["opening"]


def export_chat_settings(use_character, character_name, character_description,
                         use_scene, scene_title, scene_setting, scene_opening,
                         use_persona, persona_name, persona_description,
                         use_research, research_notes):
    settings = {
        "format": "grass-ai-chat-settings",
        "version": 1,
        "character": {
            "enabled": bool(use_character),
            "name": character_name or "",
            "description": character_description or ""
        },
        "scene": {
            "enabled": bool(use_scene),
            "title": scene_title or "",
            "setting": scene_setting or "",
            "opening": scene_opening or ""
        },
        "persona": {
            "enabled": bool(use_persona),
            "name": persona_name or "",
            "description": persona_description or ""
        },
        "research": {
            "enabled": bool(use_research),
            "notes": research_notes or ""
        }
    }
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json",
                                         prefix="grass-ai-settings-", delete=False)
    with handle:
        json.dump(settings, handle, ensure_ascii=False, indent=2)
    return handle.name


def import_chat_settings(file_path):
    if not file_path:
        raise gr.Error("Choose a Grass AI settings JSON file first.")
    try:
        with open(file_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if data.get("format") != "grass-ai-chat-settings" or data.get("version") != 1:
            raise ValueError("This is not a supported Grass AI settings file.")
        character = data.get("character", {})
        scene = data.get("scene", {})
        persona = data.get("persona", {})
        research = data.get("research", {})
        return (
            bool(character.get("enabled", True)), str(character.get("name", "")),
            str(character.get("description", "")), bool(scene.get("enabled", False)),
            str(scene.get("title", "")), str(scene.get("setting", "")),
            str(scene.get("opening", "")), bool(persona.get("enabled", False)),
            str(persona.get("name", "")), str(persona.get("description", "")),
            bool(research.get("enabled", False)), str(research.get("notes", ""))
        )
    except (OSError, json.JSONDecodeError, AttributeError, TypeError, ValueError) as error:
        raise gr.Error(f"Could not import settings: {error}")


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
    history, use_character, character_name, character_description,
    use_scene, scene_title, scene_setting, scene_opening,
    use_persona, persona_name, persona_description,
    use_research, research_notes
):
    system = BASE_PROMPT

    if use_character:
        name = (character_name or "Grass").strip()[:80]
        description = (character_description or "A friendly, expressive roleplay character.").strip()[:3000]
        system += f"\nYour character name is {name}.\nCharacter description/personality:\n{description}"

    if use_scene:
        title = (scene_title or "").strip()[:120]
        setting = (scene_setting or "").strip()[:3000]
        if title or setting:
            system += (
                "\n\nCURRENT ROLEPLAY SCENE"
                + (f"\nScene title: {title}" if title else "")
                + (f"\nSetting and situation:\n{setting}" if setting else "")
                + "\nContinue naturally from this situation and stay consistent. "
                  "Never decide the user's actions, thoughts, feelings, or dialogue."
            )

    if use_persona:
        name = (persona_name or "").strip()[:80]
        description = (persona_description or "").strip()[:3000]
        if name or description:
            system += (
                "\n\nUSER PERSONA (the person the user is roleplaying as):"
                + (f"\nPersona name: {name}" if name else "")
                + (f"\nPersona details:\n{description}" if description else "")
                + "\nUse this information to recognize and address the user's roleplay character. "
                  "Do not speak, act, or make decisions for the user's persona."
            )

    if use_research and (research_notes or "").strip():
        system += (
            "\n\nOPTIONAL CHARACTER RESEARCH / IMAGE REFERENCE NOTES\n"
            "Use these notes as reference, but do not treat uncertain fan theories as canon. "
            "Keep the roleplay consistent with the user's character settings.\n"
            + (research_notes or "").strip()[:5000]
        )

    messages = [{"role": "system", "content": system}]
    for item in (history or [])[-24:]:
        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content[:5000]})
    return messages


def research_character(character_name, search_prompt, enabled):
    if not enabled:
        return "Turn on the character research toggle first."
    name = (character_name or "").strip()
    prompt = (search_prompt or "").strip()
    if not name:
        return "Enter a character name in the Character section first."

    query = " ".join(part for part in [name, prompt] if part).strip()
    image_query = quote_plus(query or name)
    lines = [f"Search query: {query}"]

    try:
        response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": name,
                "format": "json",
                "srlimit": 3,
            },
            headers={"User-Agent": "GrassAI/1.0 (character reference lookup)"},
            timeout=12,
        )
        response.raise_for_status()
        results = response.json().get("query", {}).get("search", [])
        if results:
            lines.append("\nWikipedia quick results:")
            for result in results:
                title = result.get("title", "")
                snippet = result.get("snippet", "").replace("<span class=\"searchmatch\">", "").replace("</span>", "")
                lines.append(f"- {title}: {snippet}")
                lines.append(f"  https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}")
        else:
            lines.append("\nNo Wikipedia match found. Try a more specific character name.")
    except requests.RequestException:
        lines.append("\nWikipedia lookup was unavailable. You can still use the image-search links below.")

    lines.extend([
        "\nImage / fanart searches (open these to browse results):",
        f"Google Images: https://www.google.com/search?tbm=isch&q={image_query}",
        f"DuckDuckGo Images: https://duckduckgo.com/?iax=images&ia=images&q={image_query}",
        f"Fanart search: https://www.google.com/search?tbm=isch&q={quote_plus(name + ' fanart')}",
        "\nTip: upload an image reference below if your model supports image input. Free models do not all support vision.",
    ])
    return "\n".join(lines)


def encode_image(path):
    if not path:
        return None
    if not os.path.isfile(path):
        return None
    size = os.path.getsize(path)
    if size > 5 * 1024 * 1024:
        raise ValueError("Image is larger than 5 MB. Please use a smaller image.")
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as image_file:
        encoded = base64.b64encode(image_file.read()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def render_history(messages):
    # Keep the chat display text-only; image data is sent privately to the model.
    return [
        {"role": item["role"], "content": item["content"]}
        for item in messages
        if isinstance(item, dict)
        and item.get("role") in ("user", "assistant")
        and isinstance(item.get("content"), str)
    ]


def send_message(
    message, store, selected_chat, image_path,
    use_character, character_name, character_description,
    use_scene, scene_title, scene_setting, scene_opening,
    use_persona, persona_name, persona_description,
    use_research, research_notes
):
    message = (message or "").strip()
    store = store or {}
    if not selected_chat or selected_chat not in store:
        selected_chat = next(iter(store), None)
    if not selected_chat:
        selected_chat = str(uuid.uuid4())
        store[selected_chat] = {"title": "Chat 1", "messages": []}
    if not message and not image_path:
        return gr.update(), store, gr.update(), "", None

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return (
            render_history(store[selected_chat]["messages"]) + [
                {"role": "assistant", "content": "Grass AI is missing its OpenRouter key. Add OPENROUTER_API_KEY in Render environment variables."}
            ],
            store, gr.update(), "", None
        )

    chat_data = store[selected_chat]
    history = chat_data["messages"]

    # Treat the configured opening scene as the assistant's actual first message,
    # not merely as background instructions in the system prompt.
    if use_scene and not history and (scene_opening or "").strip():
        history.append({"role": "assistant", "content": scene_opening.strip()[:3000]})

    user_text = message or "Please look at this image reference."
    display_text = user_text + (" [Image reference attached]" if image_path else "")
    api_messages = make_messages(
        history, use_character, character_name, character_description,
        use_scene, scene_title, scene_setting, scene_opening,
        use_persona, persona_name, persona_description,
        use_research, research_notes
    )

    try:
        image_data = encode_image(image_path) if image_path else None
        if image_path and not image_data:
            raise ValueError("The selected image could not be read.")
        if image_data:
            api_messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {"type": "image_url", "image_url": {"url": image_data}},
                ],
            })
        else:
            api_messages.append({"role": "user", "content": user_text[:5000]})

        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-Title": "Grass AI",
            },
            json={
                "model": MODEL,
                "messages": api_messages,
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
                part.get("text", "") for part in answer if isinstance(part, dict)
            )
        answer = str(answer).strip() or "*The character pauses, then looks back at you.*"
    except ValueError as error:
        answer = str(error)
    except requests.Timeout:
        answer = "The model took too long to respond. Try sending your message again."
    except requests.HTTPError:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except Exception:
            detail = response.text
        answer = f"OpenRouter error: {str(detail)[:700]}"
    except (KeyError, IndexError):
        answer = "The AI returned an unexpected response. Try again."
    except requests.RequestException as error:
        answer = f"Connection error: {str(error)[:400]}"

    history.append({"role": "user", "content": display_text[:5000]})
    history.append({"role": "assistant", "content": answer})
    chat_data["messages"] = history[-60:]

    if chat_data["title"].startswith("Chat ") and message:
        chat_data["title"] = message[:32] + ("…" if len(message) > 32 else "")

    choices = [(data["title"], chat_id) for chat_id, data in store.items()]
    return render_history(chat_data["messages"]), store, gr.update(choices=choices, value=selected_chat), "", None


def new_chat(store):
    store = store or {}
    chat_id = str(uuid.uuid4())
    number = len(store) + 1
    store[chat_id] = {"title": f"Chat {number}", "messages": []}
    choices = [(data["title"], key) for key, data in store.items()]
    return store, gr.update(choices=choices, value=chat_id), []


def switch_chat(chat_id, store):
    store = store or {}
    if not chat_id or chat_id not in store:
        return []
    return render_history(store[chat_id]["messages"])


def delete_chat(store, selected_chat):
    store = store or {}
    if selected_chat in store:
        del store[selected_chat]
    if not store:
        chat_id = str(uuid.uuid4())
        store[chat_id] = {"title": "Chat 1", "messages": []}
    selected = next(iter(store))
    choices = [(data["title"], key) for key, data in store.items()]
    return store, gr.update(choices=choices, value=selected), render_history(store[selected]["messages"])


with gr.Blocks(title="Grass AI") as demo:
    gr.Markdown("# 🌱 Grass AI\n### Make a character. Choose a scene. Start a story.")

    chat_store = gr.State({})
    with gr.Row():
        chat_picker = gr.Dropdown(label="Your chats", choices=[], value=None, scale=5)
        new_chat_button = gr.Button("＋ New chat", scale=1)
        delete_chat_button = gr.Button("Delete", scale=1)

    with gr.Accordion("Character", open=True):
        use_character = gr.Checkbox(label="Enable character settings", value=True)
        with gr.Row():
            character_name = gr.Textbox(label="Character name", value="Grass", placeholder="Who are you chatting with?")
            character_description = gr.Textbox(
                label="Personality / character description",
                value="Friendly, playful, expressive, and good at roleplay.",
                placeholder="Describe the character and their personality...",
                lines=3,
            )

    with gr.Accordion("🎬 Scene setup", open=False):
        use_scene = gr.Checkbox(label="Enable scene", value=False)
        scene_preset = gr.Dropdown(
            label="Load a ready-made scene",
            choices=list(SCENE_PRESETS.keys()),
            value=None,
            interactive=True
        )
        load_scene_button = gr.Button("Load selected scene")
        scene_title = gr.Textbox(label="Scene title", placeholder="e.g. Lost in the Hotel")
        scene_setting = gr.Textbox(label="Setting and situation", placeholder="Where does the scene take place? What is happening?", lines=4)
        scene_opening = gr.Textbox(label="Opening scene", placeholder="Write the opening narration or the first thing the character says...", lines=4)

    with gr.Accordion("Import / export chat settings", open=False):
        gr.Markdown("Export your character, scene, persona, and research settings as a JSON file. Importing a settings file replaces those settings, but does not import or delete conversation history.")
        export_settings_button = gr.Button("Export settings (.json)")
        settings_download = gr.File(label="Your exported settings", interactive=False)
        settings_upload = gr.File(label="Import settings (.json)", file_types=[".json"], type="filepath")
        import_settings_button = gr.Button("Import settings")

    with gr.Accordion("👤 User persona", open=False):
        use_persona = gr.Checkbox(label="Enable user persona", value=False)
        persona_name = gr.Textbox(label="Persona name", placeholder="What is your roleplay character called?")
        persona_description = gr.Textbox(
            label="Persona description",
            placeholder="Describe your character's appearance, personality, species, role, etc.",
            lines=4,
        )

    with gr.Accordion("🔎 Character research & image reference", open=False):
        use_research = gr.Checkbox(label="Enable character research and image references", value=False)
        search_prompt = gr.Textbox(
            label="What should I search for?",
            value="official character information, appearance, personality, fanart",
            placeholder="e.g. fanart, official art, appearance, lore...",
        )
        research_button = gr.Button("Search character")
        research_notes = gr.Textbox(
            label="Research notes (added to the AI prompt when enabled)",
            lines=7,
            interactive=True,
        )
        image_reference = gr.Image(
            label="Optional image reference (vision-capable model required)",
            type="filepath",
            height=180,
        )

    chatbot = gr.Chatbot(label="Chat", height=520, placeholder="Your story starts here...")
    with gr.Row():
        message_box = gr.Textbox(
            label="Message",
            placeholder="Type your message...",
            lines=2,
            scale=6,
        )
        send_button = gr.Button("Send", variant="primary", scale=1)

    load_scene_button.click(
        fn=apply_scene_preset,
        inputs=[scene_preset],
        outputs=[use_scene, scene_title, scene_setting, scene_opening],
    )

    settings_inputs = [
        use_character, character_name, character_description,
        use_scene, scene_title, scene_setting, scene_opening,
        use_persona, persona_name, persona_description,
        use_research, research_notes,
    ]
    settings_outputs = [
        use_character, character_name, character_description,
        use_scene, scene_title, scene_setting, scene_opening,
        use_persona, persona_name, persona_description,
        use_research, research_notes,
    ]
    export_settings_button.click(
        fn=export_chat_settings,
        inputs=settings_inputs,
        outputs=[settings_download],
    )
    import_settings_button.click(
        fn=import_chat_settings,
        inputs=[settings_upload],
        outputs=settings_outputs,
    )

    research_button.click(
        fn=research_character,
        inputs=[character_name, search_prompt, use_research],
        outputs=[research_notes],
    )

    send_inputs = [
        message_box, chat_store, chat_picker, image_reference,
        use_character, character_name, character_description,
        use_scene, scene_title, scene_setting, scene_opening,
        use_persona, persona_name, persona_description,
        use_research, research_notes,
    ]
    send_outputs = [chatbot, chat_store, chat_picker, message_box, image_reference]
    send_button.click(fn=send_message, inputs=send_inputs, outputs=send_outputs)
    message_box.submit(fn=send_message, inputs=send_inputs, outputs=send_outputs)

    new_chat_button.click(fn=new_chat, inputs=[chat_store], outputs=[chat_store, chat_picker, chatbot])
    delete_chat_button.click(fn=delete_chat, inputs=[chat_store, chat_picker], outputs=[chat_store, chat_picker, chatbot])
    chat_picker.change(fn=switch_chat, inputs=[chat_picker, chat_store], outputs=[chatbot])


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    demo.queue(max_size=20).launch(
        server_name="0.0.0.0",
        server_port=port,
        theme=gr.themes.Soft(),
        show_error=True,
    )
