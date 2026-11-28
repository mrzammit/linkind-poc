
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

# Enable local protocol diagnostic logging.
logging.basicConfig(
    level=logging.ERROR,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logging.getLogger("aidot.device_client").setLevel(logging.WARNING)

CONTROLLER_IP = "192.168.1.146"
BULB_COUNT = 72

# Pixel format:
# Red, Green, Blue, Cool White, Warm White
COLORS = {
    "red": "ff00000000",
    "green": "00ff000000",
    "blue": "0000ff0000",
    "white": "ffffff0000",
    "yellow": "ffff000000",
    "cyan": "00ffff0000",
    "purple": "ff00ff0000",
    "coolwhite": "0000004000",
    "warmwhite": "0000000040",
    "off": "0000000000",
}


def generate_payload(sequence, repeat=1):
    if not sequence:
        raise ValueError("Color sequence cannot be empty.")

    if repeat < 1:
        raise ValueError("Repeat must be at least 1.")

    for color in sequence:
        if len(bytes.fromhex(color)) != 5:
            raise ValueError("Each bulb must contain five bytes.")

    pixels = [
        sequence[(i // repeat) % len(sequence)]
        for i in range(BULB_COUNT)
    ]

    header = f"01{BULB_COUNT:02x}00"
    payload = header + "".join(pixels)

    expected_length = 3 + (BULB_COUNT * 5)

    assert len(bytes.fromhex(payload)) == expected_length

    return payload


async def send_pattern(
    controller,
    sequence,
    repeat=1,
    explicit_mode=True,
):
    payload = generate_payload(sequence, repeat)

    attributes = {
        "colorSync": payload,
    }

    if explicit_mode:
        attributes.update({
            "OnOff": 1,
            "EffectMode": 65535,
        })

    print(f"Bulbs per color: {repeat}")
    print(f"Total bulbs: {BULB_COUNT}")
    print(f"Payload size: {len(bytes.fromhex(payload))} bytes")
    print(f"Explicit canvas mode: {explicit_mode}")

    await controller.send_dev_attr(attributes)


async def set_pattern(
    controller,
    sequence,
    repeat=1,
    explicit_mode=False,
):
    print(f"Sequence: {', '.join(sequence)}")

    colors = [COLORS[color] for color in sequence]

    await send_pattern(
        controller,
        colors,
        repeat,
        explicit_mode,
    )


async def get_canvas(controller):
    print("Requesting current canvas from controller...")

    await controller.send_action(
        ["colorSync"],
        "getDevAttrReq",
    )

    print("Canvas request dispatched.")
    print("Watch diagnostic output for getDevAttrResp.")


async def white_test(controller):
    sequence = [
        "ff00000000",  # Red
        "00ff000000",  # Green
        "0000ff0000",  # Blue
        "0000004000",  # Cool white
        "0000000040",  # Warm white
        "0000004040",  # Both white channels
        "0000000000",  # Off
        "ffffff0000",  # RGB white
    ]

    print("\nWhite channel identification test:")
    print("  Bulb 1: Red")
    print("  Bulb 2: Green")
    print("  Bulb 3: Blue")
    print("  Bulb 4: Cool white (64)")
    print("  Bulb 5: Warm white (64)")
    print("  Bulb 6: Both channels (64 each)")
    print("  Bulb 7: Off")
    print("  Bulb 8: RGB white")
    print("  Pattern repeats every 8 bulbs.\n")

    await send_pattern(controller, sequence)


async def white_gradient_test(controller):
    sequence = [
        "0000004000",  # 64 CW / 0 WW
        "0000003010",  # 48 CW / 16 WW
        "0000002020",  # 32 CW / 32 WW
        "0000001030",  # 16 CW / 48 WW
        "0000000040",  # 0 CW / 64 WW
        "0000000000",  # Off
    ]

    print("\nWhite channel blending test:")
    print("  Bulbs  1-2: 64 CW /  0 WW")
    print("  Bulbs  3-4: 48 CW / 16 WW")
    print("  Bulbs  5-6: 32 CW / 32 WW")
    print("  Bulbs  7-8: 16 CW / 48 WW")
    print("  Bulbs 9-10:  0 CW / 64 WW")
    print("  Bulbs 11-12: Off")
    print("  Pattern repeats every 12 bulbs.\n")

    await send_pattern(
        controller,
        sequence,
        repeat=2,
    )


def show_status(controller):
    status = controller.status

    print(f"Online: {status.online}")
    print(f"Connected: {controller.connect_and_login}")
    print(f"Power: {status.on}")
    print(f"RGBW: {status.rgbw}")
    print(f"CCT: {status.cct}")
    print(f"Brightness: {status.dimming}")
    print(f"Effect: {getattr(status, 'effect', None)}")


def show_help():
    print("""
Basic commands:
  on              Turn lights on
  off             Turn lights off
  red             Solid red
  green           Solid green
  blue            Solid blue
  warm            2700K white
  cool            6500K white
  dim             25% brightness
  bright          100% brightness
  status          Show controller status

Pattern commands:
  pattern         Alternating red and green
  pattern2        Same pattern with explicit canvas mode
  christmas       Two red, two green
  peppermint      Alternating red and RGB white
  patriotic       Alternating red, white, and blue
  chiefs          Alternating red and yellow

Diagnostic commands:
  whitetest       Identify white LED channels
  whitegradient   Test white channel blending
  getcanvas       Request current canvas from controller

Other commands:
  help            Show available commands
  exit            Disconnect and quit
""")


async def main():
    username = input("AiDot email: ")
    password = getpass("AiDot password: ")

    ip = input(
        f"Controller IP address [{CONTROLLER_IP}]: "
    ).strip() or CONTROLLER_IP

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

            if not 0 <= index < len(devices):
                print("Invalid device selection.")
                return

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

                "warm": lambda: controller.async_set_cct(
                    2700
                ),

                "cool": lambda: controller.async_set_cct(
                    6500
                ),

                "dim": lambda: controller.async_set_brightness(
                    64
                ),

                "bright": lambda: controller.async_set_brightness(
                    255
                ),

                "pattern": lambda: set_pattern(
                    controller,
                    ["red", "green"],
                ),

                "pattern2": lambda: set_pattern(
                    controller,
                    ["red", "green"],
                    explicit_mode=True,
                ),

                "christmas": lambda: set_pattern(
                    controller,
                    ["red", "green"],
                    repeat=2,
                    explicit_mode=True,
                ),

                "peppermint": lambda: set_pattern(
                    controller,
                    ["red", "white"],
                    explicit_mode=True,
                ),

                "patriotic": lambda: set_pattern(
                    controller,
                    ["red", "white", "blue"],
                    explicit_mode=True,
                ),

                "chiefs": lambda: set_pattern(
                    controller,
                    ["red", "yellow"],
                    explicit_mode=True,
                ),

                "whitetest": lambda: white_test(
                    controller
                ),

                "whitegradient": lambda: white_gradient_test(
                    controller
                ),

                "getcanvas": lambda: get_canvas(
                    controller
                ),
            }

            show_help()

            while True:
                command = await asyncio.to_thread(
                    input,
                    "\nCommand> "
                )

                command = command.strip().lower()

                if not command:
                    continue

                if command == "exit":
                    break

                elif command == "help":
                    show_help()

                elif command == "status":
                    show_status(controller)

                elif command in commands:
                    try:
                        await commands[command]()
                        print("Command dispatched.")

                    except Exception as exc:
                        print(
                            f"Command failed: "
                            f"{type(exc).__name__}: {exc}"
                        )

                else:
                    print("Unknown command. Type help.")

        finally:
            print("\nDisconnecting...")
            await client.async_cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExited.")
