import logging
import json
from dotenv import load_dotenv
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
from db import get_caller, upsert_caller

logger = logging.getLogger("agent")

load_dotenv(".env.local")


class Assistant(Agent):
    def __init__(self, initial_instructions: str = SYSTEM_PROMPT) -> None:
        super().__init__(instructions=initial_instructions)

    @function_tool
    async def lookup_caller(self, context: RunContext, user_id: str):
        """Lookup caller memory by user ID or caller phone/identifier.

        Args:
            user_id: The unique ID or identifier of the caller (e.g. caller phone number or username).
        """
        logger.info(f"LLM tool call: lookup_caller for user_id={user_id}")
        caller = get_caller(user_id)
        if caller:
            logger.info(f"Found caller record: {caller}")
            return json.dumps(caller)
        return json.dumps({"status": "not_found", "message": "No previous record found for this caller."})

    @function_tool
    async def save_caller_facts(self, context: RunContext, user_id: str, name: str, language_preference: str = "Hinglish", target_role: str = "", current_level: str = "", topics_covered: str = "", mistakes_noted: str = ""):
        """Automatically save or update caller facts in the SQLite database as you learn them.

        Args:
            user_id: The unique identifier for the user.
            name: The caller's name.
            language_preference: Preferred language (English, Hinglish, or Hindi).
            target_role: The role they are practicing for (e.g. Software Engineer, Product Manager).
            current_level: Candidate's skill level (e.g. Junior, Mid, Senior, Beginner).
            topics_covered: Topics or question types covered during session.
            mistakes_noted: Areas of improvement or recurring mistakes noted.
        """
        logger.info(f"LLM tool call: save_caller_facts for user_id={user_id}, name={name}")
        facts = {
            "target_role": target_role,
            "current_level": current_level,
            "topics_covered": topics_covered,
            "mistakes_noted": mistakes_noted
        }
        # Filter out empty fields
        facts = {k: v for k, v in facts.items() if v}
        saved_record = upsert_caller(user_id=user_id, name=name, language_preference=language_preference, facts=facts)
        logger.info(f"Saved caller record to DB: {saved_record}")
        return json.dumps({"status": "success", "record": saved_record})


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    # Extract user identity if passed in room metadata or participant identity
    # Default to 'user_1' if not provided for seamless local web testing
    user_id = "user_1"
    for participant in ctx.room.remote_participants.values():
        if participant.identity:
            user_id = participant.identity
            break

    logger.info(f"Initializing session for user_id={user_id}")
    caller_data = get_caller(user_id)

    # Dynamic instructions based on caller history
    instructions = SYSTEM_PROMPT
    if caller_data:
        logger.info(f"Existing caller found for room session: {caller_data}")
        facts_str = json.dumps(caller_data.get("facts", {}))
        instructions += f"\n\nCONTEXT FOR CURRENT CALLER:\n- User ID: {caller_data['user_id']}\n- Name: {caller_data['name']}\n- Language Preference: {caller_data.get('language_preference', 'Hinglish')}\n- Saved Facts: {facts_str}\n- Last Interaction: {caller_data.get('last_interaction')}\n"
        instructions += f"\nINSTRUCTION: Greet the caller by name ({caller_data['name']}), welcome them back, and briefly mention continuing from their previous session context ({facts_str})."
    else:
        logger.info(f"New caller for room session: user_id={user_id}")
        instructions += f"\n\nCONTEXT FOR CURRENT CALLER:\n- User ID: {user_id}\n- Status: New caller. Ask for their name and target job role early in the conversation, and automatically save their details."

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="multi"),
        llm=google.LLM(
            model="gemini-3.5-flash-lite",
        ),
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
            "rahi", "rha", "rhi", "mujhe", "mera", "meri", "hum", "tum", "apna", "apni",
            "karke", "karo", "karna", "tha", "thi", "the", "ab", "kab", "tab", "sab"
        }

        words = set(transcript.split())
        has_hindi_words = not words.isdisjoint(hindi_keywords)

        if has_devanagari or has_hindi_words:
            logger.info(f"Detected Hindi/Hinglish speech: '{ev.transcript}'. Setting locale to hi-IN")
            session.tts.update_options(voice="Anisha", locale="hi-IN")
        else:
            logger.info(f"Detected English speech: '{ev.transcript}'. Setting locale to en-IN")
            session.tts.update_options(voice="Anisha", locale="en-IN")

    await session.start(
        agent=Assistant(initial_instructions=instructions),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind
                    == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)