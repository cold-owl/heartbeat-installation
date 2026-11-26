
import math
import socket
import time
import random
from collections import deque

import pygame


# ============================================================
# CONFIGURATION
# ============================================================

WIDTH = 1440
HEIGHT = 900
FPS = 60

UDP_HOST = "127.0.0.1"
UDP_PORT = 5055

WINDOW_TITLE = "PULSE // Live Heart Monitor"

BG = (5, 9, 18)
PANEL = (10, 19, 32)
PANEL_LIGHT = (14, 27, 43)
WHITE = (235, 245, 255)
MUTED = (105, 133, 157)
DIM = (43, 67, 87)

CYAN = (50, 225, 235)
GREEN = (80, 240, 180)
GOLD = (255, 190, 75)
ORANGE = (255, 125, 75)
RED = (255, 75, 115)

# BPM colour themes
def get_theme(bpm):
    if bpm <= 0:
        return CYAN
    if bpm < 60:
        return (90, 155, 255)
    if bpm < 80:
        return GREEN
    if bpm < 100:
        return GOLD
    if bpm < 120:
        return ORANGE
    return RED


# ============================================================
# INITIALIZATION
# ============================================================

pygame.init()

screen = pygame.display.set_mode(
    (WIDTH, HEIGHT),
    pygame.RESIZABLE
)

pygame.display.set_caption(WINDOW_TITLE)

canvas = pygame.Surface((WIDTH, HEIGHT)).convert()

clock = pygame.time.Clock()

font_small = pygame.font.SysFont("segoeui", 15)
font_medium = pygame.font.SysFont("segoeui", 21)
font_large = pygame.font.SysFont("segoeui", 34, bold=True)
font_bpm = pygame.font.SysFont("segoeui", 116, bold=True)
font_title = pygame.font.SysFont("segoeui", 27, bold=True)
font_label = pygame.font.SysFont("consolas", 13, bold=True)
font_huge = pygame.font.SysFont("segoeui", 45, bold=True)

# UDP listener
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
udp.bind((UDP_HOST, UDP_PORT))
udp.setblocking(False)

print(f"[DISPLAY] Listening on {UDP_HOST}:{UDP_PORT}")


# ============================================================
# LIVE DATA
# ============================================================

bpm = 0.0
display_bpm = 0.0

last_packet_time = 0
last_beat_time = 0

beat_count = 0
session_start = time.time()

beat_flash = 0.0

bpm_history = deque(maxlen=100)
wave_history = deque([0.0] * 240, maxlen=240)

last_history_update = 0
last_wave_update = 0

show_hud = True
fullscreen = False

# Background particles
particles = []

for _ in range(65):
    particles.append({
        "x": random.randint(0, WIDTH),
        "y": random.randint(0, HEIGHT),
        "speed": random.uniform(5, 20),
        "size": random.choice([1, 1, 2]),
        "phase": random.uniform(0, math.tau)
    })


# ============================================================
# DRAWING HELPERS
# ============================================================

def draw_text(surface, text, font, color, pos):
    image = font.render(str(text), True, color)
    surface.blit(image, pos)
    return image.get_rect(topleft=pos)


def centered_text(surface, text, font, color, center):
    image = font.render(str(text), True, color)
    rect = image.get_rect(center=center)
    surface.blit(image, rect)
    return rect


def rounded_panel(surface, rect, color=PANEL, radius=22,
                  border=(25, 48, 68), border_width=1):
    pygame.draw.rect(
        surface,
        color,
        rect,
        border_radius=radius
    )

    if border_width:
        pygame.draw.rect(
            surface,
            border,
            rect,
            width=border_width,
            border_radius=radius
        )


def draw_glow(surface, center, radius, color, strength=1.0):
    """Layered translucent glow."""

    glow = pygame.Surface(
        (radius * 4, radius * 4),
        pygame.SRCALPHA
    )

    cx = cy = radius * 2

    for i in range(9, 0, -1):
        r = int(radius * i / 5)
        alpha = int(3 * strength * (10 - i))

        pygame.draw.circle(
            glow,
            (*color, max(0, min(255, alpha))),
            (cx, cy),
            r
        )

    surface.blit(
        glow,
        (center[0] - cx, center[1] - cy),
        special_flags=pygame.BLEND_RGBA_ADD
    )


def draw_background(surface, elapsed):
    surface.fill(BG)

    # Subtle grid
    for x in range(0, WIDTH, 48):
        pygame.draw.line(
            surface,
            (10, 22, 34),
            (x, 0),
            (x, HEIGHT),
            1
        )

    for y in range(0, HEIGHT, 48):
        pygame.draw.line(
            surface,
            (10, 22, 34),
            (0, y),
            (WIDTH, y),
            1
        )

    # Background particles
    for p in particles:
        p["y"] -= p["speed"] / FPS

        if p["y"] < 0:
            p["y"] = HEIGHT
            p["x"] = random.randint(0, WIDTH)

        brightness = int(
            30 + 20 * math.sin(elapsed + p["phase"])
        )

        pygame.draw.circle(
            surface,
            (brightness, brightness + 12, brightness + 22),
            (int(p["x"]), int(p["y"])),
            p["size"]
        )


def draw_header(surface, connected):
    draw_text(
        surface,
        "PULSE",
        font_title,
        WHITE,
        (54, 34)
    )

    draw_text(
        surface,
        "// LIVE BIO-SIGNAL MONITOR",
        font_label,
        MUTED,
        (157, 43)
    )

    # Connection indicator
    dot_color = GREEN if connected else RED

    pygame.draw.circle(
        surface,
        dot_color,
        (1212, 48),
        5
    )

    status = "SENSOR CONNECTED" if connected else "WAITING FOR SENSOR"

    draw_text(
        surface,
        status,
        font_label,
        dot_color,
        (1228, 40)
    )

    pygame.draw.line(
        surface,
        (24, 43, 60),
        (54, 76),
        (1386, 76),
        1
    )


# ============================================================
# HEARTBEAT ORB
# ============================================================

def draw_heart(surface, center, size, color):
    """Draw a simple geometric heart symbol."""

    points = []

    for i in range(100):
        t = math.tau * i / 100

        x = 16 * math.sin(t) ** 3

        y = (
            13 * math.cos(t)
            - 5 * math.cos(2 * t)
            - 2 * math.cos(3 * t)
            - math.cos(4 * t)
        )

        points.append((
            int(center[0] + x * size / 32),
            int(center[1] - y * size / 32)
        ))

    pygame.draw.polygon(surface, color, points)


def draw_orb(surface, center, color, elapsed):
    pulse = max(0.0, beat_flash)

    breathing = math.sin(elapsed * 1.3) * 3
    outer_radius = int(180 + breathing + pulse * 16)

    # Outer glow
    draw_glow(
        surface,
        center,
        outer_radius,
        color,
        0.6 + pulse
    )

    # Outer rings
    pygame.draw.circle(
        surface,
        (*color,),
        center,
        outer_radius,
        1
    )

    pygame.draw.circle(
        surface,
        (26, 59, 78),
        center,
        158,
        1
    )

    pygame.draw.circle(
        surface,
        color,
        center,
        139,
        1
    )

    # Rotating small orbit markers
    for i in range(4):
        angle = elapsed * 0.35 + i * math.pi / 2

        x = center[0] + math.cos(angle) * 165
        y = center[1] + math.sin(angle) * 165

        pygame.draw.circle(
            surface,
            color,
            (int(x), int(y)),
            3
        )

    # Inner orb
    orb_radius = int(119 + pulse * 7)

    pygame.draw.circle(
        surface,
        (9, 22, 35),
        center,
        orb_radius
    )

    pygame.draw.circle(
        surface,
        (*color,),
        center,
        orb_radius,
        2
    )

    # Heart symbol
    draw_glow(
        surface,
        center,
        48,
        color,
        0.45 + pulse
    )

    draw_heart(
        surface,
        center,
        68 + int(pulse * 7),
        color
    )

    # Small orbit ticks
    for i in range(48):
        angle = math.tau * i / 48

        r1 = 145
        r2 = 151 if i % 4 == 0 else 148

        x1 = center[0] + math.cos(angle) * r1
        y1 = center[1] + math.sin(angle) * r1

        x2 = center[0] + math.cos(angle) * r2
        y2 = center[1] + math.sin(angle) * r2

        pygame.draw.line(
            surface,
            color if i % 4 == 0 else DIM,
            (int(x1), int(y1)),
            (int(x2), int(y2)),
            2
        )


# ============================================================
# ECG TRACE
# ============================================================

def ecg_shape(phase):
    """
    Decorative ECG-style pulse.
    This is a visualization of detected beats, not a medical ECG.
    """

    points = [
        (0.00, 0.00),
        (0.20, 0.00),
        (0.28, 0.08),
        (0.34, -0.08),
        (0.39, 0.00),
        (0.47, 0.00),
        (0.52, -0.90),
        (0.56, 1.65),
        (0.61, -0.28),
        (0.68, 0.00),
        (0.78, 0.00),
        (0.86, 0.18),
        (0.94, 0.00),
        (1.00, 0.00)
    ]

    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]

        if x1 <= phase <= x2:
            amount = (phase - x1) / (x2 - x1)
            return y1 + (y2 - y1) * amount

    return 0.0


def draw_ecg(surface, rect, color, elapsed):
    rounded_panel(surface, rect, PANEL, 18)

    draw_text(
        surface,
        "LIVE PULSE TRACE",
        font_label,
        MUTED,
        (rect.x + 22, rect.y + 18)
    )

    draw_text(
        surface,
        "DETECTED BEAT",
        font_label,
        color,
        (rect.right - 153, rect.y + 18)
    )

    graph = pygame.Rect(
        rect.x + 20,
        rect.y + 53,
        rect.width - 40,
        rect.height - 72
    )

    # Centerline
    mid_y = graph.centery

    pygame.draw.line(
        surface,
        (27, 48, 64),
        (graph.left, mid_y),
        (graph.right, mid_y),
        1
    )

    # Vertical grid
    for i in range(1, 9):
        x = graph.left + graph.width * i / 9

        pygame.draw.line(
            surface,
            (18, 37, 52),
            (int(x), graph.top),
            (int(x), graph.bottom),
            1
        )

    # Draw scrolling waveform
    if len(wave_history) > 2:
        coords = []

        for i, value in enumerate(wave_history):
            x = graph.left + i * graph.width / (len(wave_history) - 1)
            y = mid_y - value * graph.height * 0.38

            coords.append((int(x), int(y)))

        if len(coords) > 1:
            pygame.draw.lines(
                surface,
                color,
                False,
                coords,
                2
            )


# ============================================================
# BPM HISTORY GRAPH
# ============================================================

def draw_history(surface, rect, color):
    rounded_panel(surface, rect, PANEL, 18)

    draw_text(
        surface,
        "HEART RATE HISTORY",
        font_label,
        MUTED,
        (rect.x + 20, rect.y + 17)
    )

    draw_text(
        surface,
        "BPM",
        font_label,
        color,
        (rect.right - 54, rect.y + 17)
    )

    graph = pygame.Rect(
        rect.x + 20,
        rect.y + 53,
        rect.width - 40,
        rect.height - 72
    )

    # Reference lines
    for i in range(1, 4):
        y = graph.top + i * graph.height / 4

        pygame.draw.line(
            surface,
            (24, 44, 60),
            (graph.left, int(y)),
            (graph.right, int(y)),
            1
        )

    if len(bpm_history) >= 2:
        values = list(bpm_history)

        low = max(0, min(values) - 10)
        high = max(values) + 10

        if high - low < 20:
            high = low + 20

        coords = []

        for i, value in enumerate(values):
            x = graph.left + i * graph.width / (len(values) - 1)

            normalized = (value - low) / (high - low)

            y = graph.bottom - normalized * graph.height

            coords.append((int(x), int(y)))

        if len(coords) > 1:
            pygame.draw.lines(
                surface,
                color,
                False,
                coords,
                3
            )

            pygame.draw.circle(
                surface,
                WHITE,
                coords[-1],
                4
            )


# ============================================================
# STATISTICS
# ============================================================

def draw_stat_card(surface, rect, title, value, suffix, color):
    rounded_panel(surface, rect, PANEL, 16)

    draw_text(
        surface,
        title,
        font_label,
        MUTED,
        (rect.x + 18, rect.y + 15)
    )

    draw_text(
        surface,
        value,
        font_large,
        color,
        (rect.x + 18, rect.y + 42)
    )

    draw_text(
        surface,
        suffix,
        font_small,
        MUTED,
        (rect.x + 18, rect.y + 84)
    )


# ============================================================
# MAIN INTERFACE
# ============================================================

def draw_interface(surface, elapsed):
    connected = (
        last_packet_time > 0
        and time.time() - last_packet_time < 3.0
    )

    color = get_theme(display_bpm)

    draw_background(surface, elapsed)
    draw_header(surface, connected)

    # Main BPM card
    main_rect = pygame.Rect(54, 105, 1332, 435)
    rounded_panel(surface, main_rect, PANEL, 26)

    # Main orb
    orb_center = (420, 322)

    draw_orb(
        surface,
        orb_center,
        color,
        elapsed
    )

    # BPM number
    bpm_text = "--" if display_bpm <= 0 else str(int(round(display_bpm)))

    centered_text(
        surface,
        bpm_text,
        font_bpm,
        WHITE,
        (1000, 284)
    )

    centered_text(
        surface,
        "B E A T S   P E R   M I N U T E",
        font_label,
        MUTED,
        (1000, 365)
    )

    centered_text(
        surface,
        "LIVE HEART RATE",
        font_medium,
        color,
        (1000, 425)
    )

    # Status
    if connected:
        status_text = "SIGNAL ACTIVE"
        status_color = GREEN
    else:
        status_text = "PLACE FINGER ON SENSOR"
        status_color = MUTED

    centered_text(
        surface,
        status_text,
        font_label,
        status_color,
        (1000, 485)
    )

    # Lower information panels
    draw_ecg(
        surface,
        pygame.Rect(54, 565, 850, 245),
        color,
        elapsed
    )

    draw_history(
        surface,
        pygame.Rect(930, 565, 456, 245),
        color
    )

    # Statistics
    session_seconds = int(time.time() - session_start)

    minutes = session_seconds // 60
    seconds = session_seconds % 60

    valid_history = list(bpm_history)

    average_bpm = (
        sum(valid_history) / len(valid_history)
        if valid_history else 0
    )

    draw_stat_card(
        surface,
        pygame.Rect(54, 830, 310, 0),
        "SESSION",
        f"{minutes:02d}:{seconds:02d}",
        "TIME ELAPSED",
        color
    ) if False else None

    # Footer
    pygame.draw.line(
        surface,
        (24, 43, 60),
        (54, 832),
        (1386, 832),
        1
    )

    draw_text(
        surface,
        f"BEATS DETECTED  {beat_count}",
        font_label,
        MUTED,
        (58, 850)
    )

    draw_text(
        surface,
        f"SESSION  {minutes:02d}:{seconds:02d}",
        font_label,
        MUTED,
        (350, 850)
    )

    draw_text(
        surface,
        f"AVERAGE  {average_bpm:.0f} BPM" if average_bpm else "AVERAGE  --",
        font_label,
        MUTED,
        (650, 850)
    )

    draw_text(
        surface,
        "F11 FULLSCREEN     H HIDE HUD     ESC EXIT",
        font_label,
        MUTED,
        (1010, 850)
    )

    if not show_hud:
        # Keep the main orb and BPM visible.
        pass


# ============================================================
# RECEIVE UDP DATA
# ============================================================

def receive_data():
    global bpm
    global display_bpm
    global last_packet_time
    global last_beat_time
    global beat_count
    global beat_flash
    global last_history_update

    while True:
        try:
            data, address = udp.recvfrom(1024)

        except BlockingIOError:
            break

        except OSError:
            break

        try:
            message = data.decode("utf-8").strip()
            parts = message.split(",")

            if len(parts) != 2:
                continue

            message_type = parts[0]

            if message_type == "BPM":
                value = float(parts[1])

                if 0 < value <= 250:
                    bpm = value
                    last_packet_time = time.time()

                    if time.time() - last_history_update > 1.0:
                        bpm_history.append(value)
                        last_history_update = time.time()

                    print(f"[UDP RECEIVED] BPM,{value:.1f}")

            elif message_type == "BEAT":
                last_beat_time = time.time()
                last_packet_time = time.time()

                beat_count += 1
                beat_flash = 1.0

                print(f"[UDP RECEIVED] BEAT,{parts[1]}")

        except (ValueError, UnicodeDecodeError):
            continue


# ============================================================
# MAIN LOOP
# ============================================================

def main():
    global running
    global fullscreen
    global screen
    global beat_flash
    global display_bpm
    global last_wave_update
    global show_hud

    running = True
    start_time = time.time()

    while running:
        dt = clock.tick(FPS) / 1000.0
        elapsed = time.time() - start_time

        receive_data()

        # Smooth the displayed BPM
        if bpm > 0:
            display_bpm += (bpm - display_bpm) * min(1.0, dt * 3.5)

        # Fade beat flash
        beat_flash = max(0.0, beat_flash - dt * 2.8)

        # Generate a decorative ECG trace synchronized
        # to the most recently detected beat.
        if time.time() - last_wave_update > 1 / 60:
            if last_beat_time > 0 and bpm > 0:
                interval = 60.0 / max(bpm, 1)
                phase = (
                    (time.time() - last_beat_time) % interval
                ) / interval

                wave_value = ecg_shape(phase)
            else:
                wave_value = 0.0

            wave_history.append(wave_value)
            last_wave_update = time.time()

        # Events
        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:
                    running = False

                elif event.key == pygame.K_F11:
                    fullscreen = not fullscreen

                    if fullscreen:
                        screen = pygame.display.set_mode(
                            (0, 0),
                            pygame.FULLSCREEN
                        )
                    else:
                        screen = pygame.display.set_mode(
                            (WIDTH, HEIGHT),
                            pygame.RESIZABLE
                        )

                elif event.key == pygame.K_h:
                    show_hud = not show_hud

        # Render at fixed logical resolution
        draw_interface(
            canvas,
            elapsed
        )

        # Hide detailed panels if HUD disabled
        if not show_hud:
            # A minimal clean screen mode can be added later.
            pass

        # Scale to actual window size
        screen_width, screen_height = screen.get_size()

        scaled = pygame.transform.smoothscale(
            canvas,
            (screen_width, screen_height)
        )

        screen.blit(scaled, (0, 0))

        pygame.display.flip()

    udp.close()
    pygame.quit()


if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        udp.close()
        pygame.quit()
