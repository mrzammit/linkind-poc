
import asyncio
import logging
from getpass import getpass

import aiohttp

from aidot.client import AidotClient
from aidot.const import (
    CONF_DEVICE_LIST,
    CONF_NAME,
    CONF_MODEL_ID,
    CONF_AES_KEY,
)

# Avoid exposing credentials in library diagnostic logs.
logging.getLogger("aidot").setLevel(logging.CRITICAL)


async def main():
    username = input("AiDot email: ")
    password = getpass("AiDot password: ")
    ip = input("Controller IP address: ")

    async with aiohttp.ClientSession() as session:
        client = AidotClient(
            session=session,
            country_code="US",
            username=username,
            password=password,
        )

        try:
            print("Authenticating...")
            await client.async_post_login()
            print("Authenticated successfully.")

            print("Retrieving devices...")
            result = await client.async_get_all_device()
            devices = result[CONF_DEVICE_LIST]

            if not devices:
                print("No devices found.")
                return

            for i, device in enumerate(devices):
                print(
                    f"{i}: "
                    f"{device.get(CONF_NAME)} "
                    f"({device.get(CONF_MODEL_ID)})"
                )

            index = int(input("Select device number: "))
            device = devices[index]

            if not device.get(CONF_AES_KEY):
                print("No local encryption key available.")
                return

            controller = client.get_device_client(device)
            controller.update_ip_address(ip)

            print("Connecting directly to controller...")

            for _ in range(30):
                if controller.connect_and_login:
                    break
                await asyncio.sleep(1)
            else:
                print("Local connection failed or timed out.")
                return

            print("Connected and authenticated locally.")

            commands = {
                "on": controller.async_turn_on,
                "off": controller.async_turn_off,
                "red": lambda: controller.async_set_rgbw(
                    (255, 0, 0, 0)
                ),
                "green": lambda: controller.async_set_rgbw(
                    (0, 255, 0, 0)
                ),
                "blue": lambda: controller.async_set_rgbw(
                    (0, 0, 255, 0)
                ),
                "warm": lambda: controller.async_set_cct(2700),
                "cool": lambda: controller.async_set_cct(6500),
                "dim": lambda: controller.async_set_brightness(64),
                "bright": lambda: controller.async_set_brightness(255),
            }

            while True:
                command = await asyncio.to_thread(
                    input,
                    "\nCommand> "
                )
                command = command.strip().lower()

                if command == "exit":
                    break

                if command == "help":
                    print(", ".join(commands))
                    print("status, help, exit")

                elif command == "status":
                    status = controller.status
                    print(f"Online: {status.online}")
                    print(f"Power: {status.on}")
                    print(f"RGBW: {status.rgbw}")
                    print(f"CCT: {status.cct}")
                    print(f"Brightness: {status.dimming}")

                elif command in commands:
                    try:
                        await commands[command]()
                        print("Command dispatched.")
                    except Exception as exc:
                        print(f"Command failed: {type(exc).__name__}")

                else:
                    print("Unknown command. Type help.")

        finally:
            await client.async_cleanup()


if __name__ == "__main__":
    asyncio.run(main())
