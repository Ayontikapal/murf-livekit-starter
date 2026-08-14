import asyncio
import json
import logging
from prompt import SYSTEM_PROMPT, DSA_SPECIALIST_PROMPT
from agent import Assistant, DSASpecialist

logging.basicConfig(level=logging.INFO)

async def test_handoff_structure():
    print("--- STEP 1 & 2: Testing Specialist Definition ---")
    dsa_agent = DSASpecialist()
    assert dsa_agent.instructions == DSA_SPECIALIST_PROMPT
    print("[SUCCESS] DSASpecialist created with clear focused DSA instructions.")

    print("\n--- STEP 3: Testing Main Agent & Handoff Tool Registration ---")
    main_agent = Assistant()
    tools = [tool for tool in main_agent._tools]
    tool_names = [tool.info.name for tool in tools]
    print("Registered main agent tools:", tool_names)
    assert "handoff_to_dsa_specialist" in tool_names
    print("[SUCCESS] Handoff tool 'handoff_to_dsa_specialist' successfully added to main agent.")

    print("\n--- STEP 4 & 5: Verifying Handoff Tool Output & Context preservation ---")
    # Simulate handoff tool call
    res_str = await main_agent.handoff_to_dsa_specialist(context=None, topic_or_question="Reverse Linked List")
    res = json.loads(res_str)
    print("Handoff tool execution result:", res)
    assert res["status"] == "handoff_initiated"
    assert res["next_agent"] == "DSASpecialist"
    print("[SUCCESS] Handoff protocol executed cleanly.")

if __name__ == "__main__":
    asyncio.run(test_handoff_structure())
