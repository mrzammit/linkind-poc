
import asyncio
import json
import logging

from getpass import getpass
from pathlib import Path

import aiohttp

from aidot.client import AidotClient
from aidot.const import (
    CONF_DEVICE_LIST,
    CONF_NAME,
    CONF_MODEL_ID,
    CONF_ID,
)

logging.getLogger("aidot").setLevel(logging.CRITICAL)

OUTPUT_DIR = Path("captures/scripts")

EFFECTS = {
    "liberty": "p_1975",
    "peppermint": "p_1973",
    "candy": "p_1985",
    "frost": "p_1979",
    "multicolored": "p_1981",
    "porch": "p_5363",
}


async def main():
    username = input("AiDot email: ")
    password = getpass("AiDot password: ")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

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
            print("Authenticated successfully.")

            result = await client.async_get_all_device()
            devices = result[CONF_DEVICE_LIST]

            if not devices:
                print("No devices found.")
                return

            for i, device in enumerate(devices):
                print(
                    f"{i}: {device.get(CONF_NAME)} "
                    f"({device.get(CONF_MODEL_ID)})"
                )

            index = int(input("\nSelect device number: "))

            if not 0 <= index < len(devices):
                print("Invalid device selection.")
                return

            device = devices[index]
            device_id = device[CONF_ID]

            for name, effect_id in EFFECTS.items():
                print(f"\nRetrieving {name} ({effect_id})...")

                endpoint = (
                    f"/devices/{device_id}/v3.0/effectModeParams"
                    f"?primitiveEffectIds={effect_id}"
                    "&isOldParams=false"
                    "&libraryId=aidot.preset"
                )

                try:
                    response = await client.async_session_get(
                        endpoint
                    )

                    filename = OUTPUT_DIR / f"{name}.json"

                    filename.write_text(
                        json.dumps(
                            response,
                            indent=2,
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )

                    print(f"Saved to: {filename}")
                    print(
                        f"File size: "
                        f"{filename.stat().st_size:,} bytes"
                    )

                    if isinstance(response, dict):
                        print(
                            "Response keys: "
                            + ", ".join(response.keys())
                        )

                        for primitive in response.get(
                            "primitive", []
                        ):
                            if isinstance(primitive, dict):
                                print(
                                    "Primitive keys: "
                                    + ", ".join(primitive.keys())
                                )

                except Exception as exc:
                    print(f"Failed: {type(exc).__name__}")

            print("\nCapture complete.")
            print(f"Output: {OUTPUT_DIR.resolve()}")

        finally:
            await client.async_cleanup()


if __name__ == "__main__":
    asyncio.run(main())
