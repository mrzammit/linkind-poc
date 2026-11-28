
# Linkind Local Control — Proof of Concept

A proof of concept for controlling Linkind permanent outdoor lights directly over a local network, without ongoing dependence on the AiDot cloud.

This project explores the underlying communication protocol, individual light addressing, custom static lighting patterns, state synchronization, and fully offline operation using the original factory controller and firmware.

## Motivation

The Linkind permanent outdoor lighting system provides individually addressable RGB lighting with dedicated warm and cool white LEDs. The official AiDot application supports custom lighting patterns, but creating complex static patterns can require manually configuring individual lights.

The goal of this project is to establish whether a local-first application can provide a more flexible lighting design experience while retaining the original hardware.

Longer-term objectives include:

- Easily generating repeating and custom lighting patterns.
- Mixing RGB colors with dedicated warm and cool white lighting.
- Designing lighting patterns against a virtual representation of a house.
- Saving and recalling custom presets.
- Reading and displaying the actual state of the lighting system.
- Operating on an isolated network without internet access.
- Implementing a native .NET controller library and web application.
- Supporting optional Home Assistant integration.

## Project Status

The functional Python proof of concept is complete.

Local control, individual bulb addressing, state synchronization, and offline authentication have been successfully demonstrated on physical hardware.

The Python implementation is intended to serve as a reference implementation for future development rather than a production-ready lighting controller.

## Tested Hardware

| Property | Value |
| --- | --- |
| Manufacturer | Linkind |
| Product | Permanent Outdoor Lights |
| Strand length | 100 ft |
| Configured light count | 72 |
| Reported maximum light count | 108 |
| Controller model ID | `LK.light.A002015` |
| Tested firmware | `3.15.70` |
| Color channels | RGB + cool white + warm white |
| Firmware modifications | None |

Compatibility with other Linkind or AiDot products has not been established.

## Validated Capabilities

### Connectivity

- [x] Direct local TCP communication
- [x] Encrypted device authentication
- [x] Initial credential retrieval through AiDot
- [x] Authentication using cached device credentials
- [x] Operation without internet access
- [x] Local authentication following a completely offline controller reboot

### Lighting Control

- [x] Power control
- [x] Global brightness control
- [x] Global RGB color control
- [x] Global white color temperature commands
- [x] Individual bulb addressing
- [x] Independent cool and warm white channels
- [x] White channel blending
- [x] Arbitrary static multicolor patterns
- [x] Repeating patterns
- [x] Individual bulbs disabled within a pattern

### State Management

- [x] Command acknowledgement correlation
- [x] Live controller state notifications
- [x] Live per-bulb canvas synchronization
- [x] On-demand retrieval of the current canvas
- [x] Interoperability with the official AiDot application
- [x] Pattern persistence after client disconnection
- [x] Pattern persistence after logical power cycles
- [x] Pattern persistence after physical power loss
- [x] Brightness adjustments without losing custom patterns

## Investigation Process

The protocol was investigated incrementally using hardware owned by the author, existing open-source libraries, controlled network captures, and repeatable experiments.

### Phase 1: Existing Library Investigation

The investigation began with the open-source python-AiDot library.

The library provided an existing implementation of:

- AiDot account authentication
- Device discovery
- Device credential retrieval
- Local TCP communication
- AES encryption and decryption
- Basic lighting commands
- Heartbeats and reconnection

This provided a working foundation without requiring firmware modifications or hardware access.

### Phase 2: Basic Local Control

A Python command-line application was created to establish a direct connection to the controller and validate basic lighting commands.

Power, RGB color, brightness, and white temperature commands were tested against physical hardware.

This established that the controller exposes a usable local communication interface.

### Phase 3: Effect Library Investigation

The AiDot effect library was examined to understand how manufacturer-provided lighting patterns are represented.

The investigation identified script-based effects and configurable color palettes.

Although this was useful for understanding the system, script-based effects were ultimately not required for the static pattern functionality targeted by this project.

### Phase 4: Network Traffic Analysis

Controlled network captures were collected while modifying lighting patterns using the official AiDot application.

The captures were filtered to the relevant local devices and TCP port.

Using the device owner's existing encryption key and the encryption implementation provided by python-AiDot, captured messages were decoded and inspected.

The investigation identified a controller attribute named `colorSync` containing the complete individual-bulb lighting canvas.

By changing one bulb at a time and comparing the resulting payloads, the canvas structure and RGB channel ordering were identified.

### Phase 5: Custom Canvas Generation

Custom canvas payloads were generated and transmitted directly to the controller using its existing attribute-setting interface.

Initial experiments included alternating red and green bulbs, grouped colors, and repeating multicolor patterns.

The controller successfully applied the generated patterns without requiring modifications to its firmware.

### Phase 6: White Channel Identification

The individual-bulb record contains five bytes.

The first three bytes were established as red, green, and blue. Controlled experiments were performed to identify the remaining two channels.

The experiments established the following ordering:

1. Red
2. Green
3. Blue
4. Cool white
5. Warm white

Additional experiments demonstrated that the two white channels can be blended to produce intermediate white temperatures.

Exact color temperature and intensity calibration remain outside the scope of this proof of concept.

### Phase 7: Persistence and Interoperability

Custom patterns were tested across:

- Client disconnection
- Logical power cycles
- Physical power loss
- Global brightness changes
- Interaction with the official AiDot application

The controller retained custom patterns independently of the Python application.

Patterns generated by the proof of concept were also reflected in the official AiDot application.

### Phase 8: Live State Synchronization

Incoming controller messages were examined to determine how lighting state is reported.

The controller provides:

- Command acknowledgements
- Global lighting state updates
- Complete per-bulb canvas notifications
- Responses to explicit attribute requests

Changes made through the official application were observed by the locally connected Python client.

Explicit requests for the `colorSync` attribute successfully returned the currently stored canvas without modifying the lights.

### Phase 9: Offline Authentication

The initial cloud authentication process was separated from normal device operation.

Device information and authentication credentials were cached locally following enrollment.

A second proof-of-concept application established a new local connection using the cached credentials without authenticating against AiDot.

The final validation was performed with internet connectivity completely disconnected.

The controller was physically power-cycled, allowed to reconnect to the local wireless network, and successfully authenticated and controlled without internet access.

This demonstrated that ongoing cloud connectivity is not required for the tested local lighting functionality.

## Protocol Overview

The following information represents observed behavior from the tested controller and firmware. It is not an official manufacturer protocol specification.

### Transport

| Property | Value |
| --- | --- |
| Transport | TCP |
| Port | `10000` |
| Byte ordering | Big-endian |
| Header size | 8 bytes |
| Magic number | `0x1EED` |
| Encryption | AES-128 ECB |
| Padding | PKCS7 |
| Message encoding | JSON |
| Command message type | `1` |
| Heartbeat message type | `2` |

The controller uses an existing device-specific encryption key and authentication credentials obtained through authorized account access.

### Packet Structure

| Offset | Length | Description |
| --- | --- | --- |
| 0 | 2 bytes | Magic number |
| 2 | 2 bytes | Message type |
| 4 | 4 bytes | Encrypted payload length |
| 8 | Variable | Encrypted JSON payload |

### Connection Lifecycle

The observed local connection lifecycle consists of:

1. Establish a TCP connection.
2. Send an encrypted authentication request.
3. Receive the authentication response.
4. Initialize the session sequence state.
5. Request device attributes.
6. Process incoming state notifications.
7. Maintain the connection using periodic heartbeats.
8. Reconnect and authenticate when necessary.

### Relevant Messages and Attributes

| Message or attribute | Purpose |
| --- | --- |
| `loginResp` | Authentication response |
| `getDevAttrReq` | Request device attributes |
| `getDevAttrResp` | Device attribute response |
| `setDevAttrReq` | Modify device attributes |
| `setDevAttrResp` | Command acknowledgement |
| `pingreq` | Heartbeat request |
| `pingresp` | Heartbeat response |
| `OnOff` | Power state |
| `Dimming` | Global brightness percentage |
| `EffectMode` | Lighting mode |
| `colorSync` | Complete individual-bulb canvas |
| `stripAdjustCount` | Reported configured light count |
| `lightCountMax` | Reported maximum light count |
| `ascNumber` | Session sequence state |

The `seq` field can be used to correlate requests with their corresponding responses.

A successful protocol acknowledgement has an observed code of `200`.

### Canvas Encoding

The `colorSync` attribute contains a hexadecimal representation of the lighting canvas.

The observed structure consists of a three-byte header followed by five bytes per configured bulb.

For the tested 72-bulb strand:

    Header:       3 bytes
    Bulb data:  360 bytes
    Total:      363 bytes

The observed header is:

    01 48 00

The second byte corresponds to the configured bulb count of 72 (`0x48`).

The precise semantics of the first and third header bytes have not been established.

Each bulb is represented by the following five-byte record:

| Byte | Channel |
| --- | --- |
| 0 | Red |
| 1 | Green |
| 2 | Blue |
| 3 | Cool white |
| 4 | Warm white |

Example pixel records:

| Color | Hexadecimal representation |
| --- | --- |
| Red | `FF00000000` |
| Green | `00FF000000` |
| Blue | `0000FF0000` |
| Yellow | `FFFF000000` |
| RGB white | `FFFFFF0000` |
| Cool white | `0000004000` |
| Warm white | `0000000040` |
| Mixed white | `0000002020` |
| Off | `0000000000` |

The dedicated white examples use reduced channel intensities, as tested during the investigation.

### Static Canvas Mode

Static custom patterns were successfully applied using the following attributes:

    OnOff: 1
    EffectMode: 65535
    colorSync: <generated canvas>

The controller stores and displays the resulting canvas independently of the connected application.

### Brightness

The observed native brightness attribute uses a percentage scale.

Changing global brightness does not overwrite the individual-bulb canvas.

### State Synchronization

The controller broadcasts complete canvas payloads when individual-bulb patterns change.

The current canvas can also be requested explicitly using `getDevAttrReq` with an attribute list containing `colorSync`.

Applications should distinguish between:

- A locally edited or desired canvas.
- The last canvas reported by the controller.
- Commands awaiting acknowledgement.

## Repository Structure

    linkind-poc/
    ├── poc.py
    ├── offline_poc.py
    ├── inspect_patterns.py
    ├── inspect_scripts.py
    ├── decode_capture.py
    ├── captures/            # Local only; excluded from Git
    ├── .gitignore
    └── README.md

### poc.py

Interactive proof of concept using AiDot authentication and direct local controller communication.

Includes basic lighting commands, static pattern generation, white channel experiments, and canvas retrieval.

### offline_poc.py

Demonstrates separation of initial device enrollment from normal local device operation.

Supports:

- Initial enrollment
- Local device credential caching
- Offline authentication
- Local lighting control

### inspect_patterns.py

Exploratory utility for inspecting available manufacturer lighting effects.

### inspect_scripts.py

Exploratory utility for investigating script-based lighting effects and their parameters.

### decode_capture.py

Diagnostic utility for decoding authorized local network captures using device-specific encryption credentials.

Raw captures and decoded output are intentionally excluded from the repository.

## Getting Started

### Prerequisites

- Python 3.12 or compatible version
- Git
- A compatible Linkind lighting controller
- Local network access to the controller
- An authorized AiDot account for initial enrollment

### Environment Setup

The proof of concept was developed and tested using Windows and PowerShell.

Create a virtual environment:

    python -m venv .venv

Install the upstream library:

    .\.venv\Scripts\python.exe -m pip install "git+https://github.com/AiDot-Development-Team/python-AiDot.git"

Install the packet analysis dependency if using the capture decoding utility:

    .\.venv\Scripts\python.exe -m pip install scapy

The core lighting-control scripts do not require packet capture utilities.

### Running the Interactive POC

    .\.venv\Scripts\python.exe poc.py

Enter authorized AiDot credentials, select the appropriate device, and provide the controller's local IP address.

### Available Commands

| Command | Description |
| --- | --- |
| `on` | Turn lights on |
| `off` | Turn lights off |
| `red` | Solid red |
| `green` | Solid green |
| `blue` | Solid blue |
| `warm` | Warm white |
| `cool` | Cool white |
| `dim` | Set brightness to approximately 25% |
| `bright` | Set brightness to 100% |
| `pattern` | Alternating red and green |
| `pattern2` | Alternating red and green with explicit canvas mode |
| `christmas` | Two red bulbs followed by two green bulbs |
| `peppermint` | Alternating red and RGB white |
| `patriotic` | Alternating red, white, and blue |
| `chiefs` | Alternating red and yellow |
| `whitetest` | White channel identification pattern |
| `whitegradient` | White channel blending experiment |
| `getcanvas` | Request the current lighting canvas |
| `status` | Display controller status |
| `help` | Display available commands |
| `exit` | Disconnect and exit |

Some diagnostic operations require logging to be enabled to display raw responses.

Use a single POC session per controller. Multiple simultaneous local sessions caused intermittent connectivity problems during testing.

## Offline Operation

Perform initial enrollment while internet access is available:

    .\.venv\Scripts\python.exe offline_poc.py enroll

This retrieves authorized device information and creates a local credential cache.

Subsequent sessions can use the cached credentials:

    .\.venv\Scripts\python.exe offline_poc.py offline

No AiDot account login is performed during offline operation.

### Credential Cache

The enrollment process creates:

    captures/device_cache.json

This file contains sensitive device authentication information.

It is stored in plaintext for proof-of-concept purposes and must be protected accordingly.

Do not commit, publish, or share this file.

Production implementations should use appropriate secure credential storage.

## Security and Privacy

This project is intended for authorized control of personally owned or explicitly authorized devices.

The investigation does not attempt to bypass device authentication or obtain credentials belonging to other users.

The following information should never be committed to the repository:

- AiDot account credentials
- Device authentication passwords
- AES encryption keys
- Authentication tokens
- Personal device identifiers
- Raw packet captures
- Decoded packet captures
- Unredacted diagnostic logs
- Cached device information
- Downloaded proprietary effect libraries

The protocol's encryption is inherited from the existing controller implementation and should not be interpreted as a modern secure transport design.

The controller's local TCP interface should not be exposed directly to the internet.

Network isolation and restricted firewall access are recommended.

## Known Limitations

- Tested against a single controller model and firmware version.
- The current POC assumes a 72-bulb strand.
- Exact white temperature calibration has not been established.
- Maximum combined RGB and white channel intensities have not been characterized.
- Concurrent local connection behavior is not fully understood.
- Long-term credential validity and rotation have not been investigated.
- Animated effects are outside the current project scope.
- The temporary credential cache is not production-ready.
- The POC does not provide a graphical lighting designer.
- Some command dispatch methods do not directly expose acknowledgement results.
- Compatibility with future firmware versions is unknown.

## Future Development

The next phase of development will focus on a native .NET implementation.

Planned components include:

- Formal protocol documentation
- Native .NET packet framing and encryption
- Protocol serialization and deserialization
- Automated protocol tests
- Persistent TCP connection management
- Authentication and heartbeat handling
- Command acknowledgement correlation
- Live lighting state synchronization
- Diagnostic command-line application
- ASP.NET Core web application
- Interactive pattern designer
- Virtual house layout editor
- Saved lighting presets
- Secure device credential storage
- Optional Home Assistant integration

The Python implementation will remain available as a reference implementation and diagnostic tool.

## Acknowledgements

This investigation builds upon the existing work of the AiDot Development Team and the open-source python-AiDot project.

https://github.com/AiDot-Development-Team/python-AiDot

The upstream library provides the foundational device authentication, transport, encryption, and local control functionality used by this proof of concept.

The protocol investigation, experimental tooling, and documentation were developed through AI-assisted engineering and validated against physical hardware.

## Disclaimer

This is an independent, unofficial research and personal automation project.

It is not affiliated with, endorsed by, or supported by Linkind or AiDot.

The documented protocol behavior is based on observations from personally owned hardware and may change with future firmware or application updates.

Use this software only with devices you own or are explicitly authorized to control.

The software is experimental and is provided without guarantees of compatibility, reliability, or fitness for a particular purpose.
