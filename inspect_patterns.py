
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
    CONF_PROPERTIES,
    CONF_LIGHT_SCRIPT_FLAGS,
    CONF_FIRMWARE_VERSION,
)

logging.getLogger("aidot").setLevel(logging.CRITICAL)

OUTPUT_DIR = Path("captures")


async def main():
    username = input("AiDot email: ")
    password = getpass("AiDot password: ")

    OUTPUT_DIR.mkdir(exist_ok=True)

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

            print("\nAvailable devices:")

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
            model_id = device[CONF_MODEL_ID]

            firmware = device.get(CONF_FIRMWARE_VERSION)
            properties = device.get(CONF_PROPERTIES, {})
            light_script_flags = properties.get(
                CONF_LIGHT_SCRIPT_FLAGS
            )

            print("\nDevice information:")
            print(f"Name: {device.get(CONF_NAME)}")
            print(f"Model: {model_id}")
            print(f"Firmware: {firmware}")
            print(f"LightScript flags: {light_script_flags}")

            manufacturer_endpoint = (
                f"/models/{model_id}/v3.0/effectModes"
                "?libraryId=aidot.preset"
            )

            if light_script_flags and firmware:
                manufacturer_endpoint += (
                    f"&version={firmware}"
                    f"&lightScriptFlags={light_script_flags}"
                )

            endpoints = {
                "favorites": (
                    f"/devices/{device_id}/v4.0/favoriteEffectMode"
                ),
                "favorite_presets": (
                    f"/devices/{device_id}/v4.0/favoriteEffectMode"
                    "?libraryId=aidot.preset"
                ),
                "manufacturer_presets": manufacturer_endpoint,
            }

            for name, endpoint in endpoints.items():
                print(f"\nRetrieving {name}...")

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

                    if isinstance(response, dict):
                        print(
                            "Response keys: "
                            + ", ".join(response.keys())
                        )

                        for key, value in response.items():
                            if isinstance(value, list):
                                print(
                                    f"  {key}: {len(value)} items"
                                )

                    elif isinstance(response, list):
                        print(f"Response: {len(response)} items")

                    else:
                        print(
                            f"Response type: "
                            f"{type(response).__name__}"
                        )

                    print(
                        f"File size: "
                        f"{filename.stat().st_size:,} bytes"
                    )

                except Exception as exc:
                    print(f"Failed: {type(exc).__name__}")

            print("\nCapture complete.")
            print(f"Output directory: {OUTPUT_DIR.resolve()}")

        finally:
            await client.async_cleanup()


if __name__ == "__main__":
    asyncio.run(main())
