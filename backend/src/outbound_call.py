"""
Outbound Call Trigger Script for AI Interview Coach (Day 6 - 10 Days of Voice Agents)

This script allows you to dispatch outbound calls via LiveKit SIP API / Linphone.
It creates a room with metadata indicating an outbound call and joins an outbound participant or triggers a LiveKit SIP participant.

Usage:
  python src/outbound_call.py --user-id "user_1" --name "Ramesh" --sip-uri "sip:ramesh@sip.linphone.org"
  python src/outbound_call.py --user-id "user_1" --room "outbound-practice-1"
"""

import asyncio
import os
import argparse
import json
import logging
from dotenv import load_dotenv
from livekit import api

load_dotenv(".env.local")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("outbound_call")

LIVEKIT_URL = os.getenv("LIVEKIT_URL")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET")


async def trigger_outbound_call(user_id: str, caller_name: str, sip_uri: str = None, room_name: str = None):
    if not room_name:
        import uuid
        room_name = f"outbound-practice-{uuid.uuid4().hex[:6]}"

    logger.info(f"Initiating outbound call for candidate: {caller_name} (User ID: {user_id})")
    logger.info(f"Target Room: {room_name}")

    lkapi = api.LiveKitAPI(
        url=LIVEKIT_URL,
        api_key=LIVEKIT_API_KEY,
        api_secret=LIVEKIT_API_SECRET
    )

    try:
        # Create room with metadata marking it as an outbound call session
        metadata_payload = json.dumps({
            "outbound": True,
            "call_type": "outbound",
            "user_id": user_id,
            "name": caller_name
        })

        room = await lkapi.room.create_room(
            api.CreateRoomRequest(
                name=room_name,
                metadata=metadata_payload,
                empty_timeout=300
            )
        )
        logger.info(f"Room '{room.name}' created successfully with outbound metadata.")

        # If a SIP URI is provided (Linphone SIP or SIP Trunk endpoint), dispatch SIP participant
        if sip_uri:
            # LiveKit expects username/phone number (e.g. "ayontika"), not full "sip:ayontika@sip.linphone.org"
            sip_user = sip_uri.split("sip:")[1].split("@")[0] if "sip:" in sip_uri else sip_uri.split("@")[0]

            trunk_id = os.getenv("LIVEKIT_SIP_OUTBOUND_TRUNK_ID", os.getenv("SIP_TRUNK_ID", "ST_EVBCLhX44TG2"))
            from_number = os.getenv("SIP_FROM_NUMBER", "anisha")
            logger.info(f"Dispatching SIP call to user '{sip_user}' from '{from_number}' (Trunk ID: {trunk_id})...")
            try:
                sip_req = api.CreateSIPParticipantRequest(
                    sip_trunk_id=trunk_id,
                    sip_call_to=sip_user,
                    sip_number=from_number,
                    room_name=room_name,
                    participant_identity=user_id,
                    participant_name=caller_name
                )
                sip_participant = await lkapi.sip.create_sip_participant(sip_req)
                logger.info(f"SIP Call dispatched! Participant ID: {sip_participant.sip_participant_id}")
            except Exception as sip_err:
                logger.warning(f"SIP API dispatch note: {sip_err}")
                logger.info(f"For Linphone softphone testing without LiveKit Cloud SIP trunk, connect Linphone to room '{room_name}' via LiveKit WebRTC token.")

        # Generate connection token for local/Linphone client testing
        grant = api.VideoGrants(room_join=True, room=room_name)
        token = api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET) \
            .with_identity(user_id) \
            .with_name(caller_name) \
            .with_grants(grant) \
            .to_jwt()

        logger.info(f"\n" + "="*70)
        logger.info(f"OUTBOUND CALL READY FOR LINPHONE ({caller_name})!")
        logger.info(f"SIP Address Target: {sip_uri}")
        logger.info(f"Room Name: {room_name}")
        logger.info(f"User ID: {user_id}")
        logger.info(f"Connection Token for Linphone / Web Client:")
        logger.info(f"{token}")
        logger.info(f"="*70 + "\n")

    finally:
        await lkapi.aclose()


def main():
    default_sip = os.getenv("LINPHONE_SIP_URI", "sip:ayontika@sip.linphone.org")
    default_name = os.getenv("DEFAULT_CANDIDATE_NAME", "Ayontika")

    parser = argparse.ArgumentParser(description="Trigger an outbound AI Interview Coach call.")
    parser.add_argument("--user-id", default="user_1", help="User ID of the candidate")
    parser.add_argument("--name", default=default_name, help="Candidate Name")
    parser.add_argument("--sip-uri", default=default_sip, help="Linphone SIP URI (e.g. sip:ayontika@sip.linphone.org)")
    parser.add_argument("--room", default="", help="Specific room name (optional)")

    args = parser.parse_args()
    asyncio.run(trigger_outbound_call(
        user_id=args.user_id,
        caller_name=args.name,
        sip_uri=args.sip_uri,
        room_name=args.room
    ))


if __name__ == "__main__":
    main()
