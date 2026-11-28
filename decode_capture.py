
import asyncio
import json
import logging
import struct

from collections import defaultdict
from getpass import getpass
from pathlib import Path

import aiohttp

from scapy.all import rdpcap, IP, TCP

from aidot.client import AidotClient
from aidot.aes_utils import aes_decrypt_to_json
from aidot.const import (
    CONF_DEVICE_LIST,
    CONF_NAME,
    CONF_MODEL_ID,
    CONF_AES_KEY,
)

logging.getLogger("aidot").setLevel(logging.CRITICAL)
logging.getLogger("scapy").setLevel(logging.ERROR)

CONTROLLER_IP = "192.168.1.146"
CONTROLLER_PORT = 10000

CAPTURE_FILE = Path("captures/canvas.pcap")
OUTPUT_FILE = Path("captures/decoded_canvas.json")

MAGIC = 0x1EED
HEADER_SIZE = 8


def extract_streams(filename):
    streams = defaultdict(list)

    for packet in rdpcap(str(filename)):
        if IP not in packet or TCP not in packet:
            continue

        ip = packet[IP]
        tcp = packet[TCP]

        if CONTROLLER_IP not in (ip.src, ip.dst):
            continue

        if CONTROLLER_PORT not in (tcp.sport, tcp.dport):
            continue

        payload = bytes(tcp.payload)

        if not payload:
            continue

        stream_id = (
            ip.src,
            tcp.sport,
            ip.dst,
            tcp.dport,
        )

        streams[stream_id].append({
            "timestamp": float(packet.time),
            "sequence": int(tcp.seq),
            "payload": payload,
        })

    return streams


def reassemble(segments):
    segments = sorted(
        segments,
        key=lambda segment: segment["sequence"],
    )

    buffer = bytearray()
    chunks = []
    next_sequence = segments[0]["sequence"]

    for segment in segments:
        sequence = segment["sequence"]
        payload = segment["payload"]

        if sequence > next_sequence:
            print("Warning: TCP sequence gap.")

            if buffer:
                chunks.append(bytes(buffer))

            buffer.clear()
            next_sequence = sequence

        overlap = next_sequence - sequence

        if overlap >= len(payload):
            continue

        payload = payload[overlap:]
        buffer.extend(payload)
        next_sequence += len(payload)

    if buffer:
        chunks.append(bytes(buffer))

    return chunks


def decode_messages(data, key):
    messages = []
    offset = 0

    while offset + HEADER_SIZE <= len(data):
        magic, message_type, body_size = struct.unpack_from(
            ">HHI", data, offset
        )

        if (
            magic != MAGIC
            or body_size == 0
            or body_size % 16 != 0
            or body_size > 1024 * 1024
        ):
            offset += 1
            continue

        start = offset + HEADER_SIZE
        end = start + body_size

        if end > len(data):
            print("Warning: incomplete message.")
            break

        ciphertext = data[start:end]

        message = {
            "message_type": message_type,
            "body_size": body_size,
            "offset": offset,
        }

        try:
            message["data"] = aes_decrypt_to_json(
                ciphertext,
                key,
            )
            message["success"] = True

        except Exception as exc:
            message["success"] = False
            message["error"] = type(exc).__name__

        messages.append(message)
        offset = end

    return messages


async def get_device_key():
    username = input("AiDot email: ")
    password = getpass("AiDot password: ")

    async with aiohttp.ClientSession() as session:
        client = AidotClient(
            session=session,
            country_code="US",
            username=username,
            password=password,
        )

        try:
            print("\nAuthenticating...")
            await client.async_post_login()

            result = await client.async_get_all_device()
            devices = result[CONF_DEVICE_LIST]

            for i, device in enumerate(devices):
                print(
                    f"{i}: {device.get(CONF_NAME)} "
                    f"({device.get(CONF_MODEL_ID)})"
                )

            index = int(input("\nSelect device number: "))
            device = devices[index]

            # Reuse the library's existing key derivation.
            controller = client.get_device_client(device)
            key = bytes(controller.aes_key)

            if len(key) != 16:
                raise ValueError("Unexpected AES key length.")

            print("Controller key retrieved successfully.")

            return key

        finally:
            await client.async_cleanup()


async def main():
    if not CAPTURE_FILE.exists():
        print(f"Capture not found: {CAPTURE_FILE}")
        return

    key = await get_device_key()

    print(f"\nReading {CAPTURE_FILE}...")

    streams = extract_streams(CAPTURE_FILE)

    print(f"Found {len(streams)} directional TCP streams.")

    output = []
    success_count = 0
    failure_count = 0

    for stream_id, segments in streams.items():
        src, sport, dst, dport = stream_id

        direction = (
            "Controller -> Phone"
            if src == CONTROLLER_IP
            else "Phone -> Controller"
        )

        print(f"\n{direction}")
        print(f"{src}:{sport} -> {dst}:{dport}")

        message_count = 0

        for chunk in reassemble(segments):
            messages = decode_messages(chunk, key)

            for message in messages:
                message_count += 1

                record = {
                    "direction": direction,
                    "source": f"{src}:{sport}",
                    "destination": f"{dst}:{dport}",
                    **message,
                }

                output.append(record)

                if message["success"]:
                    success_count += 1
                    print(
                        f"  Message {message_count}: "
                        f"Decoded ({message['body_size']} bytes)"
                    )
                else:
                    failure_count += 1
                    print(
                        f"  Message {message_count}: "
                        f"Failed ({message['error']})"
                    )

    OUTPUT_FILE.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nDecode complete.")
    print(f"Successful messages: {success_count}")
    print(f"Failed messages: {failure_count}")
    print(f"Output: {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
