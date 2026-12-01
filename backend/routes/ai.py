
import json

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    current_app
)

from flask_login import current_user

from extensions import db

from models import AIConversation

from backend.security import roles_required, audit

from backend.services.ollama_service import (
    check_ollama,
    generate_response
)

from backend.services.rag_service import (
    retrieve_knowledge,
    build_context
)

from backend.services.ai_safety import (
    SAFETY_PROMPT,
    DISCLAIMER,
    emergency_detected,
    emergency_response,
    validate_question
)

from ai.agents import AGENTS, get_agent


ai = Blueprint(
    "ai",
    __name__,
    url_prefix="/ai"
)


@ai.route("/")
@roles_required("patient", "doctor")
def index():

    history = AIConversation.query.filter_by(
        user_id=current_user.id
    ).order_by(
        AIConversation.id.desc()
    ).limit(20).all()

    allowed = (
        AGENTS
        if current_user.role == "patient"
        else {"healthcare": AGENTS["healthcare"]}
    )

    return render_template(
        "ai.html",
        history=history,
        agents=allowed
    )


@ai.route("/status")
@roles_required("patient", "doctor")
def status():

    return jsonify(check_ollama())


@ai.route("/ask", methods=["POST"])
@roles_required("patient", "doctor")
def ask():

    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request."}), 400

    question = data.get("question", "")
    agent_name = data.get("agent", "healthcare")

    if not isinstance(question, str):
        return jsonify({"error": "Invalid question."}), 400

    if not isinstance(agent_name, str):
        return jsonify({"error": "Invalid agent."}), 400

    question = question.strip()

    valid, message = validate_question(question)

    if not valid:

        return jsonify({"error": message}), 400

    agent = get_agent(agent_name)

    if agent is None:

        return jsonify({
            "error": "Unknown AI agent."
        }), 400

    if (
        current_user.role == "doctor"
        and agent_name != "healthcare"
    ):

        return jsonify({
            "error": "This agent requires a patient account."
        }), 403

    sources = []

    try:

        if emergency_detected(question):

            answer = emergency_response()

        else:

            patient_context = agent.build_patient_context(
                current_user.id
            )

            articles = retrieve_knowledge(
                question + " " + patient_context[:500]
            )

            sources = [
                {
                    "id": article["id"],
                    "title": article["title"],
                    "source": article["source"],
                    "url": article["url"]
                }
                for article in articles
            ]

            knowledge = build_context(articles)

            system_prompt = (
                SAFETY_PROMPT
                + "\n"
                + agent.AGENT_PROMPT
            )

            user_prompt = (
                "Retrieved educational references:\n"
                + knowledge[:1500]
                + "\n\nPatient record data:\n"
                + patient_context[:1800]
                + "\n\nQuestion:\n"
                + question
            )

            answer = generate_response(
                system_prompt,
                user_prompt
            )

        conversation = AIConversation(
            user_id=current_user.id,
            agent=agent_name,
            question=question,
            answer=answer,
            sources=json.dumps(sources)
        )

        db.session.add(conversation)

        audit(
            "AI assistant request completed",
            "ai",
            f"Agent: {agent_name}"
        )

        db.session.commit()

        return jsonify({
            "answer": answer,
            "agent": agent.AGENT_NAME,
            "sources": sources,
            "disclaimer": DISCLAIMER
        })
    except RuntimeError as error:

        db.session.rollback()

        if str(error).startswith("AI is busy"):
            return jsonify({
                "error": str(error)
            }), 429

        current_app.logger.exception(
            "AI generation failed"
        )

        return jsonify({
            "error": "AI generation failed. Please try again."
        }), 503
    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "AI assistant request failed"
        )

        return jsonify({
            "error": (
                "AI response unavailable. Check Ollama, "
                "available memory and server logs."
            )
        }), 503


@ai.route("/history/clear", methods=["POST"])
@roles_required("patient", "doctor")
def clear_history():

    AIConversation.query.filter_by(
        user_id=current_user.id
    ).delete()

    audit(
        "AI conversation history cleared",
        "ai"
    )

    db.session.commit()

    return jsonify({"success": True})
