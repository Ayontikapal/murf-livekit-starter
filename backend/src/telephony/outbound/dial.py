"""
Linphone Outbound Dialer (Day 6 - 10 Days of Voice Agents)

Usage:
  uv run python src/telephony/outbound/dial.py --to ayontika
  uv run python src/telephony/outbound/dial.py --to sip:ayontika@sip.linphone.org
"""

import sys
import os
import asyncio
import argparse
import json
import logging
from dotenv import load_dotenv
from livekit import api

load_dotenv(".env.local")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dial")

LIVEKIT_URL = os.getenv("LIVEKIT_URL")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET")


async def dial_outbound(to_address: str, room_name: str = None):
    # Standardize SIP URI format
    if not to_address.startswith("sip:"):
        sip_uri = f"sip:{to_address}@sip.linphone.org"
        caller_name = to_address.capitalize()
    else:
        sip_uri = to_address
        caller_name = to_address.split(":")[1].split("@")[0].capitalize()

    if not room_name:
        import uuid
        room_name = f"outbound-practice-{uuid.uuid4().hex[:6]}"

    logger.info(f"Initiating Linphone outbound call to: {sip_uri}")
    logger.info(f"Room Name: {room_name}")

    lkapi = api.LiveKitAPI(
        url=LIVEKIT_URL,
        api_key=LIVEKIT_API_KEY,
        api_secret=LIVEKIT_API_SECRET
    )

    try:
        metadata_payload = json.dumps({
            "outbound": True,
            "call_type": "outbound",
            "user_id": caller_name.lower(),
            "name": caller_name
        })

        room = await lkapi.room.create_room(
            api.CreateRoomRequest(
                name=room_name,
                metadata=metadata_payload,
                empty_timeout=300
            )
        )
        logger.info(f"Room '{room.name}' created.")

        # Extract username or phone number (LiveKit expects user identity like "ayontika", not full "sip:...")
        if "sip:" in to_address:
            sip_user = to_address.split("sip:")[1].split("@")[0]
        else:
            sip_user = to_address.split("@")[0]

        trunk_id = os.getenv("LIVEKIT_SIP_OUTBOUND_TRUNK_ID", "ST_EVBCLhX44TG2")
        from_number = os.getenv("SIP_FROM_NUMBER", "anisha")
        logger.info(f"Dispatching SIP Call to user '{sip_user}' from '{from_number}' via LiveKit SIP API (Trunk: {trunk_id})...")

        try:
            sip_req = api.CreateSIPParticipantRequest(
                sip_trunk_id=trunk_id,
                sip_call_to=sip_user,
                sip_number=from_number,
                room_name=room_name,
                participant_identity=caller_name.lower(),
                participant_name=caller_name
            )
            sip_participant = await lkapi.sip.create_sip_participant(sip_req)
            logger.info(f"SUCCESS: SIP Outbound call dispatched to Linphone! Participant ID: {sip_participant.sip_participant_id}")
        except Exception as err:
            logger.warning(f"SIP Call dispatch note: {err}")

        # WebRTC token for fallback client connection / demo caller HTML
        grant = api.VideoGrants(room_join=True, room=room_name)
        token = api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET) \
            .with_identity(caller_name.lower()) \
            .with_name(caller_name) \
            .with_grants(grant) \
            .to_jwt()

        # Save token to latest_token.txt for demo_caller.html
        try:
            with open("latest_token.txt", "w") as f:
                f.write(token)
        except Exception:
            pass

        logger.info(f"\n" + "="*70)
        logger.info(f"CALL DISPATCHED TO LINPHONE & DEMO CALLER HTML!")
        logger.info(f"Target: {sip_uri}")
        logger.info(f"Room: {room_name}")
        logger.info(f"Demo Caller HTML: open file:///{os.path.abspath('demo_caller.html')}")
        logger.info(f"Token: {token}")
        logger.info(f"="*70 + "\n")

    finally:
        await lkapi.aclose()


def main():
    default_to = os.getenv("LINPHONE_SIP_URI", "ayontika")
    parser = argparse.ArgumentParser(description="Dial an outbound call to a Linphone account.")
    parser.add_argument("--to", default=default_to, help="Linphone username or full SIP URI (e.g. ayontika)")
    parser.add_argument("--room", default="", help="Specific room name (optional)")

    args = parser.parse_args()
    asyncio.run(dial_outbound(to_address=args.to, room_name=args.room))


if __name__ == "__main__":
    main()
