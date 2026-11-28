import os
import secrets
from pathlib import Path
from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from markupsafe import Markup
from dotenv import load_dotenv

from app.config.config import BASE_DIR, GROQ_API_KEY
from app.components.retriever import create_qa_chain
from app.common.logger import get_logger

logger = get_logger(__name__)

# Ensure .env is loaded
env_file = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_file):
    load_dotenv(dotenv_path=env_file)
else:
    load_dotenv()

app = Flask(__name__)

# Production uses an explicitly configured key; local development persists a random one.
secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    if os.environ.get("VERCEL") or os.environ.get("RENDER") or os.environ.get("APP_ENV") == "production":
        raise RuntimeError("FLASK_SECRET_KEY must be configured for production.")
    secret_path = Path(app.instance_path) / "session-secret"
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "w") as secret_file:
            secret_file.write(secrets.token_hex(32))
    secret_key = secret_path.read_text().strip()
    if not secret_key:
        raise RuntimeError("Local session secret is empty; remove instance/session-secret and restart.")
app.secret_key = secret_key
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
MAX_PROMPT_LENGTH = 4000


def store_messages(messages):
    """Keep recent complete turns within the signed cookie's actual byte budget."""
    session["messages"] = [dict(message) for message in messages[-10:]]
    serializer = app.session_interface.get_signing_serializer(app)
    while len(serializer.dumps(dict(session)).encode("utf-8")) > 3500:
        history = session["messages"]
        if len(history) > 2:
            del history[:2]
        else:
            # Preserve the latest exchange as excerpts when a single turn is too large.
            largest = max(history, key=lambda message: len(message["content"]))
            largest["content"] = largest["content"][:len(largest["content"]) // 2]
    session.modified = True

def nl2br(value):
    if not value:
        return ""
    return Markup(str(value).replace("\n", "<br>\n"))

app.jinja_env.filters['nl2br'] = nl2br

@app.route("/", methods=["GET", "POST"])
def index():
    if "messages" not in session:
        session["messages"] = []

    if request.method == "POST":
        user_input = request.form.get("prompt")

        if user_input and user_input.strip():
            user_input = user_input.strip()
            if len(user_input) > MAX_PROMPT_LENGTH:
                error_msg = f"Please keep your question under {MAX_PROMPT_LENGTH} characters."
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(error=error_msg), 400
                return render_template("index.html", messages=session["messages"], error=error_msg), 400
            messages = list(session.get("messages", []))

            try:
                groq_api_key = (os.environ.get("GROQ_API_KEY") or GROQ_API_KEY or "").strip()
                if not groq_api_key:
                    raise Exception("GROQ_API_KEY is not set. Add it in Vercel Project Settings > Environment Variables and redeploy, or add it to the local .env file and restart.")

                qa_chain = create_qa_chain()
                if qa_chain is None:
                    raise Exception("QA chain could not be created. Please verify your GROQ_API_KEY in .env and ensure vectorstore/db_faiss exists.")

                response = qa_chain.invoke({"question": user_input, "chat_history": list(messages)})

                result = response.get("result", "No response received.")
                # Clean Unicode replacement character (common with smart quotes/ligatures from PDFs)
                if isinstance(result, str):
                    result = result.replace("\ufffd", "'").strip()

                messages.extend([{"role": "user", "content": user_input},
                                 {"role": "assistant", "content": str(result)}])
                store_messages(messages)
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(answer=result)
            except Exception as e:
                logger.exception("Error generating answer")
                error_msg = f"Error: {str(e)}"

                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(error=error_msg), 500

                session["chat_error"] = "The AI service is unavailable. Please try again."
                return redirect(url_for("index", keep_chat="1", _anchor="hero-chat"))

        return redirect(url_for("index", keep_chat="1", _anchor="hero-chat"))

    error = session.pop("chat_error", None)
    return render_template("index.html", messages=session.get("messages", []), error=error)

@app.route("/api/index", methods=["GET", "POST"])
def vercel_index():
    return index()

@app.route("/clear")
def clear():
    session.pop("messages", None)
    return redirect(url_for("index"))

if __name__ == "__main__":
    # macOS Control Center commonly reserves port 5000; use 5001 locally by default.
    # Hosts such as Vercel do not execute this development server entry point.
    port = int(os.environ.get("PORT", 5001))
    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        use_reloader=False
    )
