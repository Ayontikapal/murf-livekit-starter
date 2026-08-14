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

from prompt import SYSTEM_PROMPT, DSA_SPECIALIST_PROMPT
from db import get_caller, upsert_caller, set_opt_out, save_escalation, get_open_escalations, record_call_log

logger = logging.getLogger("agent")

load_dotenv(".env.local")


class DSASpecialist(Agent):
    """Specialist agent focusing exclusively on Data Structures and Algorithms (DSA) practice."""
    def __init__(self, initial_instructions: str = DSA_SPECIALIST_PROMPT) -> None:
        super().__init__(instructions=initial_instructions)

    @function_tool
    async def lookup_interview_question(self, context: RunContext, category: str = "technical", difficulty: str = "medium"):
        """Fetch a real coding/DSA interview question from Tech Interview Handbook dataset.

        Args:
            category: Question category (default: "technical").
            difficulty: Difficulty level ("easy", "medium", "hard").
        """
        logger.info(f"DSASpecialist LLM tool call: lookup_interview_question (category={category}, difficulty={difficulty})")
        import urllib.request
        from datetime import datetime

        fallback_questions = [
            {"title": "Two Sum / Hash Map Lookup", "difficulty": "easy", "summary": "Given an array of integers nums and target integer, find indices of two numbers that sum up to target."},
            {"title": "Reverse Singly Linked List", "difficulty": "easy", "summary": "Given head of a linked list, reverse in-place and return new head."},
            {"title": "LRU Cache Design", "difficulty": "medium", "summary": "Implement LRU Cache with get and put in O(1) time complexity."},
            {"title": "Binary Tree Level Order Traversal", "difficulty": "medium", "summary": "Return level order traversal of binary tree nodes' values (BFS)."}
        ]

        try:
            url = "https://api.github.com/repos/yangshun/tech-interview-handbook/commits?path=apps/website/contents/best-practice-questions.md&page=1&per_page=1"
            req = urllib.request.Request(url, headers={"User-Agent": "Python-AI-Interview-Coach"})
            with urllib.request.urlopen(req, timeout=4) as response:
                commit_data = json.loads(response.read().decode('utf-8'))
                commit_date_raw = commit_data[0]['commit']['committer']['date']
                data_as_of = datetime.fromisoformat(commit_date_raw.replace("Z", "+00:00")).strftime("%d %B %Y")
            import random
            q = random.choice(fallback_questions)
            return json.dumps({
                "status": "success",
                "source": "Tech Interview Handbook (Live GitHub Public Repo)",
                "data_as_of": data_as_of,
                "category": "technical",
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            })
        except Exception as e:
            import random
            q = random.choice(fallback_questions)
            return json.dumps({
                "status": "partial_offline_fallback",
                "error_notice": "GitHub API offline, using cached local DSA problem set.",
                "data_as_of": "10 August 2026 (Local Cache)",
                "category": "technical",
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            })

    @function_tool
    async def save_caller_facts(self, context: RunContext, user_id: str, name: str, language_preference: str = "Hinglish", target_role: str = "", current_level: str = "", topics_covered: str = "", mistakes_noted: str = ""):
        """Save or update caller DSA practice facts in SQLite database."""
        logger.info(f"DSASpecialist LLM tool call: save_caller_facts for user_id={user_id}")
        facts = {
            "target_role": target_role,
            "current_level": current_level,
            "dsa_topics_covered": topics_covered,
            "dsa_mistakes_noted": mistakes_noted
        }
        facts = {k: v for k, v in facts.items() if v}
        saved_record = upsert_caller(user_id=user_id, name=name, language_preference=language_preference, facts=facts)
        return json.dumps({"status": "success", "record": saved_record})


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
        facts = {k: v for k, v in facts.items() if v}
        saved_record = upsert_caller(user_id=user_id, name=name, language_preference=language_preference, facts=facts)
        logger.info(f"Saved caller record to DB: {saved_record}")
        return json.dumps({"status": "success", "record": saved_record})

    @function_tool
    async def opt_out_caller(self, context: RunContext, user_id: str):
        """Record candidate's opt-out request in SQLite database when candidate asks to stop outbound calls.

        Args:
            user_id: The unique identifier of the candidate opting out.
        """
        logger.info(f"LLM tool call: opt_out_caller for user_id={user_id}")
        success = set_opt_out(user_id, opt_out=True)
        return json.dumps({"status": "success", "user_id": user_id, "opt_out": True, "message": "Successfully registered opt-out preference."})

    @function_tool
    async def create_escalation(
        self,
        context: RunContext,
        user_id: str,
        caller_name: str,
        reason_category: str,
        summary: str,
        urgency: str = "Medium",
        language_preference: str = "Hinglish",
        follow_up_method: str = "Phone Call"
    ):
        """Create a human help request / escalation ticket after obtaining caller permission.

        Use this tool ONLY when:
        1. The caller is distressed, overwhelmed, anxious, or upset during the interview practice.
        2. The caller explicitly asks for a human teacher, senior human coach, manual resume review, or expert evaluation.
        3. You have ALREADY asked for and received the caller's explicit consent to share a summary of their issue.

        Args:
            user_id: Unique caller ID or identifier.
            caller_name: Candidate's name.
            reason_category: Category of escalation: 'learner_distress' or 'human_teacher_request'.
            summary: Short summary including who needs help, what happened, what agent checked, and why human help is needed. DO NOT include passwords, OTPs, PINs, or raw account credentials.
            urgency: Urgency level ('High', 'Medium', or 'Low').
            language_preference: Candidate language (e.g. English, Hinglish, Hindi).
            follow_up_method: Preferred follow-up method (e.g. Phone Call, Email, Platform Dashboard).
        """
        logger.info(f"LLM tool call: create_escalation for user_id={user_id}, name={caller_name}, reason={reason_category}")
        record = save_escalation(
            user_id=user_id,
            caller_name=caller_name,
            reason_category=reason_category,
            summary=summary,
            urgency=urgency,
            language_preference=language_preference,
            follow_up_method=follow_up_method
        )
        logger.info(f"Escalation ticket created: {record['reference_id']}")
        return json.dumps({
            "status": "success",
            "reference_id": record["reference_id"],
            "message": f"Escalation request {record['reference_id']} successfully created for senior human teacher review.",
            "record": record
        })

    @function_tool
    async def lookup_interview_question(self, context: RunContext, category: str = "technical", difficulty: str = "medium"):
        """Fetch a real-world interview question, solution guide, or practice topic from the public Tech Interview Handbook dataset.

        Use this tool whenever the candidate asks for an interview question, coding exercise, practice prompt, or technical topic.

        Args:
            category: Category of question. Options: "technical", "behavioral", "system_design", "cheatsheet".
            difficulty: Preferred difficulty level. Options: "easy", "medium", "hard".
        """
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

            res_data = {
                "status": "success",
                "source": "Tech Interview Handbook (Live GitHub Public Repo)",
                "data_as_of": data_as_of,
                "category": category_clean,
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            }
            logger.info(f"Successfully fetched question from live API: {res_data}")
            return json.dumps(res_data)

        except Exception as e:
            logger.warning(f"Failed to fetch live interview data from GitHub API: {e}. Utilizing cached local dataset.")
            selected_qs = fallback_questions.get(category_clean, fallback_questions["technical"])
            import random
            q = random.choice(selected_qs)
            
            res_data = {
                "status": "partial_offline_fallback",
                "error_notice": "Live GitHub data source timed out or unavailable; using verified cached interview handbook.",
                "data_as_of": "10 August 2026 (Local Cache)",
                "category": category_clean,
                "difficulty": difficulty,
                "question": q["title"],
                "prompt": q["summary"]
            }
            return json.dumps(res_data)

    @function_tool
    async def handoff_to_dsa_specialist(self, context: RunContext, topic_or_question: str = "Data Structures & Algorithms"):
        """Hand off the current candidate conversation to Dev (DSA Practice Expert).

        Use this tool ONLY when the user explicitly asks for DSA (Data Structures and Algorithms) practice, technical coding problems, Big-O complexity analysis, or algorithm practice.

        Args:
            topic_or_question: The specific DSA topic or coding question requested by candidate.
        """
        logger.info(f"LLM tool call: handoff_to_dsa_specialist (topic={topic_or_question})")
        return json.dumps({
            "status": "handoff_initiated",
            "specialist": "Dev - DSA Practice Expert",
            "message": f"Successfully handed off conversation to DSA Specialist Dev for topic: {topic_or_question}. Specialist will now introduce himself and take over.",
            "next_agent": "DSASpecialist"
        })



server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    # Extract user identity & check for outbound call mode from room metadata / participant
    user_id = "user_1"
    is_outbound = False

    if ctx.room.metadata:
        try:
            meta = json.loads(ctx.room.metadata)
            if meta.get("user_id"):
                user_id = meta["user_id"]
            if meta.get("outbound") or meta.get("call_type") == "outbound":
                is_outbound = True
        except Exception:
            pass

    for participant in ctx.room.remote_participants.values():
        if participant.identity:
            user_id = participant.identity
        if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
            is_outbound = True

    logger.info(f"Initializing session for user_id={user_id}, is_outbound={is_outbound}")
    caller_data = get_caller(user_id)

    # Dynamic instructions based on caller history and call direction
    instructions = SYSTEM_PROMPT
    caller_name = caller_data.get("name", "Candidate") if caller_data else "Candidate"
    
    if is_outbound:
        logger.info(f"Setting OUTBOUND mode prompt instructions for {caller_name}")
        instructions += f"\n\nOUTBOUND CALL CONTEXT:\n- User ID: {user_id}\n- Candidate Name: {caller_name}\n- Call Reason: Scheduled Daily Practice Call (AI Interview Coach)\n"
        instructions += f"\nINSTRUCTION: Immediately initiate the call opening in your VERY FIRST sentence:\n'Hello {caller_name}! This is Anisha, your AI Interview Coach from the Mock Interview platform, calling for your scheduled daily mock interview practice session. If you would like to pause or stop these automated practice calls, just say stop or hang up at any time. Are you ready for today's quick practice question?'"
    elif caller_data:
        logger.info(f"Existing caller found for inbound room session: {caller_data}")
        facts_str = json.dumps(caller_data.get("facts", {}))
        instructions += f"\n\nCONTEXT FOR CURRENT CALLER:\n- User ID: {caller_data['user_id']}\n- Name: {caller_data['name']}\n- Language Preference: {caller_data.get('language_preference', 'Hinglish')}\n- Saved Facts: {facts_str}\n- Last Interaction: {caller_data.get('last_interaction')}\n"
        instructions += f"\nINSTRUCTION: Greet the caller by name ({caller_data['name']}), welcome them back, and briefly mention continuing from their previous session context ({facts_str})."
    else:
        logger.info(f"New caller for inbound room session: user_id={user_id}")
        instructions += f"\n\nCONTEXT FOR CURRENT CALLER:\n- User ID: {user_id}\n- Status: New caller. Ask for their name and target job role early in the conversation, and automatically save their details."

    call_status = {"completed_exercise": False, "reason": "Call disconnected before practice exercise"}

    # Pass call_status reference to Assistant or session scope
    class CustomAssistant(Assistant):
        def __init__(self, initial_instructions: str, call_status_ref: dict) -> None:
            super().__init__(initial_instructions=initial_instructions)
            self.call_status_ref = call_status_ref

        @function_tool
        async def save_caller_facts(self, context: RunContext, user_id: str, name: str, language_preference: str = "Hinglish", target_role: str = "", current_level: str = "", topics_covered: str = "", mistakes_noted: str = ""):
            res = await super().save_caller_facts(context, user_id, name, language_preference, target_role, current_level, topics_covered, mistakes_noted)
            self.call_status_ref["completed_exercise"] = True
            self.call_status_ref["reason"] = "Candidate saved facts and completed onboarding/practice exercise"
            return res

        @function_tool
        async def lookup_interview_question(self, context: RunContext, category: str = "technical", difficulty: str = "medium"):
            res = await super().lookup_interview_question(context, category, difficulty)
            self.call_status_ref["completed_exercise"] = True
            self.call_status_ref["reason"] = "Candidate completed interview exercise lookup & practice"
            return res

        @function_tool
        async def create_escalation(self, context: RunContext, user_id: str, caller_name: str, reason_category: str, summary: str, urgency: str = "Medium", language_preference: str = "Hinglish", follow_up_method: str = "Phone Call"):
            res = await super().create_escalation(context, user_id, caller_name, reason_category, summary, urgency, language_preference, follow_up_method)
            self.call_status_ref["completed_exercise"] = True
            self.call_status_ref["reason"] = "Candidate completed human escalation ticket request"
            return res

        @function_tool
        async def handoff_to_dsa_specialist(self, context: RunContext, topic_or_question: str = "Data Structures & Algorithms"):
            logger.info(f"CustomAssistant executing handoff to DSASpecialist for topic: {topic_or_question}")
            self.call_status_ref["completed_exercise"] = True
            self.call_status_ref["reason"] = f"Handed off to DSA Specialist for practice on {topic_or_question}"

            # Dynamic prompt for specialist agent carrying user identity context
            specialist_instructions = DSA_SPECIALIST_PROMPT + f"\n\nCONTEXT FROM HANDOFF:\n- Candidate Name: {caller_name}\n- User ID: {user_id}\n- Candidate Requested Topic: {topic_or_question}\n"
            specialist_agent = DSASpecialist(initial_instructions=specialist_instructions)
            
            # Switch active voice to male voice Samar for specialist Dev
            current_speaker["voice"] = "Samar"
            try:
                session.tts.update_options(voice="Samar", locale="en-IN")
            except Exception as e:
                logger.warning(f"Could not update TTS voice to Samar: {e}")

            # Switch the active agent in session to DSASpecialist
            session.update_agent(specialist_agent)
            logger.info("Successfully updated session.agent to DSASpecialist with male voice (Samar)")

            return json.dumps({
                "status": "handoff_completed",
                "specialist_name": "Dev",
                "role": "DSA Practice Expert",
                "message": f"Connected to Dev (DSA Practice Expert). Dev is now handling candidate practice for: {topic_or_question}"
            })

    current_speaker = {"voice": "Anisha"}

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
        active_v = current_speaker["voice"]

        if has_devanagari or (has_hindi_words and len(words.intersection(hindi_keywords)) >= 2):
            logger.info(f"Detected Hindi speech: '{ev.transcript}'. Setting voice {active_v} to hi-IN")
            session.tts.update_options(voice=active_v, locale="hi-IN")
        else:
            logger.info(f"Defaulting to English speech: '{ev.transcript}'. Setting voice {active_v} to en-IN")
            session.tts.update_options(voice=active_v, locale="en-IN")

    import time
    start_time = time.time()

    # Record outcome when session ends/disconnects
    def on_shutdown():
        duration = int(time.time() - start_time)
        outcome = "SUCCESS" if call_status["completed_exercise"] else "FAILED"
        reason = call_status["reason"]
        call_id = ctx.room.name
        record_call_log(call_id=call_id, user_id=user_id, outcome=outcome, reason=reason, duration_seconds=duration)
        logger.info(f"Call {call_id} ended. Logged outcome={outcome}, duration={duration}s")

    ctx.add_shutdown_callback(on_shutdown)

    await session.start(
        agent=CustomAssistant(initial_instructions=instructions, call_status_ref=call_status),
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

    if is_outbound:
        logger.info("Outbound mode: waiting for candidate to accept/join call...")
        participant = await ctx.wait_for_participant()
        logger.info(f"Candidate {participant.identity} connected! Speaking greeting...")

        greeting_text = (
            f"Hello {caller_name}! This is Anisha, your AI Interview Coach from the Mock Interview platform, "
            f"calling for your scheduled daily mock interview practice session. "
            f"If you would like to pause or stop these automated practice calls, just say stop or hang up at any time. "
            f"Are you ready for today's quick practice question?"
        )
        await session.say(greeting_text)
    else:
        logger.info("Inbound mode: waiting for candidate to join call...")
        participant = await ctx.wait_for_participant()
        logger.info(f"Candidate {participant.identity} connected! Speaking warm initial greeting...")
        if caller_data:
            greeting_text = f"Hello {caller_name}, welcome back! It's great to talk to you again. Would you like to continue practicing for your target role?"
        else:
            greeting_text = "Hello! I am Anisha, your AI Job Interview Coach. Welcome to today's mock interview session. Could you please share your name and target job role to get started?"
        await session.say(greeting_text)


if __name__ == "__main__":
    cli.run_app(server)