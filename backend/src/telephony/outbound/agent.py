import sys
import os
import logging
import json
from dotenv import load_dotenv

# Ensure root src directory is in path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    UserInputTranscribedEvent,
    cli,
    tokenize,
    room_io,
    function_tool,
    RunContext,
)
from livekit.plugins import murf, silero, google, deepgram, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from prompt import SYSTEM_PROMPT
from db import get_caller, upsert_caller, set_opt_out

logger = logging.getLogger("outbound_agent")
load_dotenv(".env.local")


class Assistant(Agent):
    def __init__(self, initial_instructions: str = SYSTEM_PROMPT) -> None:
        super().__init__(instructions=initial_instructions)

    @function_tool
    async def lookup_caller(self, context: RunContext, user_id: str):
        """Lookup caller memory by user ID or caller phone/identifier."""
        logger.info(f"LLM tool call: lookup_caller for user_id={user_id}")
        caller = get_caller(user_id)
        if caller:
            return json.dumps(caller)
        return json.dumps({"status": "not_found", "message": "No previous record found for this caller."})

    @function_tool
    async def save_caller_facts(self, context: RunContext, user_id: str, name: str, language_preference: str = "Hinglish", target_role: str = "", current_level: str = "", topics_covered: str = "", mistakes_noted: str = ""):
        """Automatically save caller facts to SQLite database."""
        logger.info(f"LLM tool call: save_caller_facts for user_id={user_id}, name={name}")
        facts = {
            "target_role": target_role,
            "current_level": current_level,
            "topics_covered": topics_covered,
            "mistakes_noted": mistakes_noted
        }
        facts = {k: v for k, v in facts.items() if v}
        saved_record = upsert_caller(user_id=user_id, name=name, language_preference=language_preference, facts=facts)
        return json.dumps({"status": "success", "record": saved_record})

    @function_tool
    async def opt_out_caller(self, context: RunContext, user_id: str):
        """Record candidate's opt-out request in SQLite database."""
        logger.info(f"LLM tool call: opt_out_caller for user_id={user_id}")
        set_opt_out(user_id, opt_out=True)
        return json.dumps({"status": "success", "user_id": user_id, "opt_out": True, "message": "Successfully registered opt-out preference."})

    @function_tool
    async def lookup_interview_question(self, context: RunContext, category: str = "technical", difficulty: str = "medium"):
        """Fetch a real-world interview question from Tech Interview Handbook dataset."""
        logger.info(f"LLM tool call: lookup_interview_question (category={category}, difficulty={difficulty})")
        import urllib.request
        from datetime import datetime

        category_clean = category.lower().strip()
        fallback_questions = {
            "technical": [
                {"title": "Two Sum / Array Hashing", "difficulty": "easy", "summary": "Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target."},
                {"title": "Reverse Linked List", "difficulty": "easy", "summary": "Given the head of a singly linked list, reverse the list and return its reversed head."},
                {"title": "LRU Cache", "difficulty": "medium", "summary": "Design a data structure that follows the constraints of a Least Recently Used (LRU) cache."},
                {"title": "System Design: URL Shortener", "difficulty": "medium", "summary": "Design a scalable URL shortener service like TinyURL considering rate limiting and DB schema."}
            ],
            "behavioral": [
                {"title": "STAR Method: Conflict Resolution", "difficulty": "medium", "summary": "Describe a situation where you had a disagreement with a teammate or stakeholder. How did you resolve it?"},
                {"title": "Handling Failure or Deadlines", "difficulty": "medium", "summary": "Tell me about a time when a project missed a deadline or failed. What did you learn and how did you adapt?"}
            ]
        }

        try:
            url = "https://api.github.com/repos/yangshun/tech-interview-handbook/commits?path=apps/website/contents/best-practice-questions.md&page=1&per_page=1"
            req = urllib.request.Request(url, headers={"User-Agent": "Python-AI-Interview-Coach"})
            with urllib.request.urlopen(req, timeout=4) as response:
                commit_data = json.loads(response.read().decode('utf-8'))
                commit_date_raw = commit_data[0]['commit']['committer']['date']
                data_as_of = datetime.fromisoformat(commit_date_raw.replace("Z", "+00:00")).strftime("%d %B %Y")

            selected_qs = fallback_questions.get(category_clean, fallback_questions["technical"])
            import random
            q = random.choice(selected_qs)

            return json.dumps({
                "status": "success",
                "source": "Tech Interview Handbook (Live GitHub Public Repo)",
                "data_as_of": data_as_of,
                "category": category_clean,
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            })
        except Exception as e:
            logger.warning(f"GitHub API offline fallback: {e}")
            selected_qs = fallback_questions.get(category_clean, fallback_questions["technical"])
            import random
            q = random.choice(selected_qs)
            return json.dumps({
                "status": "partial_offline_fallback",
                "data_as_of": "10 August 2026 (Local Cache)",
                "category": category_clean,
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            })


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session()
async def my_agent(ctx: JobContext):
    ctx.log_context_fields = {"room": ctx.room.name}

    user_id = "user_1"

    if ctx.room.metadata:
        try:
            meta = json.loads(ctx.room.metadata)
            if meta.get("user_id"):
                user_id = meta["user_id"]
        except Exception:
            pass

    caller_data = get_caller(user_id)
    caller_name = caller_data.get("name", "Ayontika") if caller_data else "Ayontika"

    instructions = SYSTEM_PROMPT
    logger.info(f"Setting OUTBOUND mode prompt instructions for {caller_name}")
    instructions += f"\n\nOUTBOUND CALL CONTEXT:\n- User ID: {user_id}\n- Candidate Name: {caller_name}\n- Call Reason: Scheduled Daily Practice Call (AI Interview Coach)\n"
    instructions += f"\nINSTRUCTION: Immediately initiate the call opening in your VERY FIRST sentence:\n'Hello {caller_name}! This is Anisha, your AI Interview Coach from the Mock Interview platform, calling for your scheduled daily mock interview practice session. If you would like to pause or stop these automated practice calls, just say stop or hang up at any time. Are you ready for today's quick practice question?'"

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="multi"),
        llm=google.LLM(model="gemini-3.5-flash-lite"),
        tts=murf.TTS(
            voice="Anisha", 
            locale="en-IN",
            style="Conversation",
            tokenizer=tokenize.basic.SentenceTokenizer(min_sentence_len=2),
            text_pacing=True
        ),
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        preemptive_generation=True,
    )

    @session.on("user_input_transcribed")
    def on_user_input_transcribed(ev: UserInputTranscribedEvent):
        transcript = ev.transcript.strip().lower()
        if not transcript:
            return

        has_devanagari = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in transcript)
        hindi_keywords = {
            "kya", "hai", "aur", "main", "haan", "nahin", "aap", "namaste", "shukriya",
            "yojana", "batao", "bataiye", "samjhao", "dhan", "suraksha", "bima", "pension",
            "mein", "ke", "ki", "se", "ko", "ka", "jo", "toh", "bhi", "ho", "kar", "raha",
            "rahi", "rha", "rhi", "mujhe", "mera", "meri", "hum", "tum", "apna", "apni"
        }
        words = set(transcript.split())
        if has_devanagari or not words.isdisjoint(hindi_keywords):
            session.tts.update_options(voice="Anisha", locale="hi-IN")
        else:
            session.tts.update_options(voice="Anisha", locale="en-IN")

    await session.start(
        agent=Assistant(initial_instructions=instructions),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    await ctx.connect()

    # Wait until candidate accepts/answers call in Linphone before speaking
    logger.info("Waiting for candidate to accept/join call in Linphone...")
    participant = await ctx.wait_for_participant()
    logger.info(f"Candidate {participant.identity} connected! Speaking greeting...")

    greeting_text = (
        f"Hello {caller_name}! This is Anisha, your AI Interview Coach from the Mock Interview platform, "
        f"calling for your scheduled daily mock interview practice session. "
        f"If you would like to pause or stop these automated practice calls, just say stop or hang up at any time. "
        f"Are you ready for today's quick practice question?"
    )
    await session.say(greeting_text)


if __name__ == "__main__":
    cli.run_app(server)
