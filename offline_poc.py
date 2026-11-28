import asyncio
import json
import logging
import sys
from pathlib import Path
from getpass import getpass

import aiohttp
from aidot.client import AidotClient
from aidot.device_client import DeviceClient
from aidot.const import (
    CONF_ID, CONF_DEVICE_LIST, CONF_NAME, CONF_MODEL_ID,
    CONF_AES_KEY, CONF_PASSWORD,
)
from poc import set_pattern, white_test, white_gradient_test, show_status

logging.getLogger('aidot').setLevel(logging.CRITICAL)
logging.getLogger('aidot.device_client').setLevel(logging.CRITICAL)

CACHE_FILE = Path(__file__).parent / 'captures' / 'device_cache.json'
DEFAULT_IP = '192.168.1.146'


def sanitize_device(device):
    omitted = []
    sentinel = object()

    def clean(value):
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    omitted.append(type(key).__name__)
                    continue
                cleaned = clean(item)
                if cleaned is not sentinel:
                    result[key] = cleaned
            return result
        if isinstance(value, (list, tuple)):
            result = []
            for item in value:
                cleaned = clean(item)
                if cleaned is not sentinel:
                    result.append(cleaned)
            return result
        omitted.append(type(value).__name__)
        return sentinel

    result = clean(device)
    for key in (CONF_ID, CONF_PASSWORD, CONF_AES_KEY):
        if not result.get(key) or result[key] != device.get(key):
            raise ValueError(f'Required credential field missing or changed: {key}')
    if not isinstance(result[CONF_AES_KEY][0], str) or not result[CONF_AES_KEY][0]:
        raise ValueError('Missing usable AES key.')
    print(f'Excluded {len(omitted)} unsupported metadata objects.')
    return result


async def enroll():
    username = input('AiDot email: ')
    password = getpass('AiDot password: ')
    ip = input(f'Controller IP [{DEFAULT_IP}]: ').strip() or DEFAULT_IP

    async with aiohttp.ClientSession() as session:
        client = AidotClient(session=session, country_code='US',
                             username=username, password=password)
        try:
            print('Authenticating with AiDot...')
            await client.async_post_login()
            print('Authentication successful.')
            print('Retrieving devices...')
            result = await client.async_get_all_device()
            devices = result[CONF_DEVICE_LIST]
            if not devices:
                print('No devices found.')
                return
            for i, device in enumerate(devices):
                print(f'{i}: {device.get(CONF_NAME)} ({device.get(CONF_MODEL_ID)})')
            try:
                index = int(input('Select device number: '))
            except ValueError:
                print('Invalid selection.')
                return
            if not 0 <= index < len(devices):
                print('Invalid selection.')
                return
            device = sanitize_device(devices[index])
            user_id = client.login_info.get(CONF_ID)
            if not user_id:
                raise ValueError('Missing user ID.')
            cache = {'ip_address': ip, 'user_info': {CONF_ID: user_id},
                     'device': device}
            cache_json = json.dumps(cache, indent=2, allow_nan=False)
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(cache_json, encoding='utf-8')
            print('Enrollment successful.')
            print(f'Device cache saved to: {CACHE_FILE}')
            print('Sensitive plaintext credentials: do not commit or share.')
        finally:
            await client.async_cleanup()


async def get_canvas(controller):
    await controller.send_action(['colorSync'], 'getDevAttrReq')
    print('Canvas requested; raw response logging is disabled.')


async def offline():
    if not CACHE_FILE.exists():
        print('Run enrollment first.')
        return
    try:
        cache = json.loads(CACHE_FILE.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        print('Unable to read cache. Run enrollment again.')
        return
    device = cache['device']
    user_info = cache['user_info']
    default_ip = cache.get('ip_address', DEFAULT_IP)
    ip = input(f'Controller IP [{default_ip}]: ').strip() or default_ip
    print(f'Device: {device.get(CONF_NAME)}')
    print(f'Model: {device.get(CONF_MODEL_ID)}')
    print('Using cached device credentials; skipping cloud login.')
    async with aiohttp.ClientSession() as session:
        client = AidotClient(session=session, country_code='US', username='', password='')
        controller = None
        try:
            controller = DeviceClient(device, user_info, client)
            controller.update_ip_address(ip)
            print('Connecting locally...')
            for _ in range(30):
                if controller.connect_and_login:
                    break
                await asyncio.sleep(1)
            else:
                print('Local connection timed out.')
                return
            print('Local authentication successful.')
            commands = {
                'on': controller.async_turn_on,
                'off': controller.async_turn_off,
                'red': lambda: controller.async_set_rgbw((255, 0, 0, 0)),
                'green': lambda: controller.async_set_rgbw((0, 255, 0, 0)),
                'blue': lambda: controller.async_set_rgbw((0, 0, 255, 0)),
                'warm': lambda: controller.async_set_cct(2700),
                'cool': lambda: controller.async_set_cct(6500),
                'dim': lambda: controller.async_set_brightness(64),
                'bright': lambda: controller.async_set_brightness(255),
                'pattern': lambda: set_pattern(controller, ['red', 'green']),
                'pattern2': lambda: set_pattern(controller, ['red', 'green'], explicit_mode=True),
                'christmas': lambda: set_pattern(controller, ['red', 'green'], repeat=2, explicit_mode=True),
                'peppermint': lambda: set_pattern(controller, ['red', 'white'], explicit_mode=True),
                'patriotic': lambda: set_pattern(controller, ['red', 'white', 'blue'], explicit_mode=True),
                'chiefs': lambda: set_pattern(controller, ['red', 'yellow'], explicit_mode=True),
                'whitetest': lambda: white_test(controller),
                'whitegradient': lambda: white_gradient_test(controller),
                'getcanvas': lambda: get_canvas(controller),
            }
            def help_commands():
                print('Available commands:')
                print('  ' + '\n  '.join([*commands, 'status', 'help', 'exit']))
            help_commands()
            while True:
                command = (await asyncio.to_thread(input, '\nCommand> ')).strip().lower()
                if not command:
                    continue
                if command == 'exit':
                    break
                if command == 'help':
                    help_commands()
                    continue
                if command == 'status':
                    show_status(controller)
                    continue
                if command not in commands:
                    print('Unknown command. Type help.')
                    continue
                try:
                    await commands[command]()
                    print('Command dispatched (not an acknowledgement).')
                except Exception as exc:
                    print(f'Command failed: {type(exc).__name__}')
        finally:
            print('Disconnecting...')
            if controller is not None:
                await controller.close()
            await client.async_cleanup()


async def main():
    if len(sys.argv) != 2 or sys.argv[1].lower() not in ('enroll', 'offline'):
        print('Usage: offline_poc.py enroll | offline')
        return
    if sys.argv[1].lower() == 'enroll':
        await enroll()
    else:
        await offline()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('\nExited.')
