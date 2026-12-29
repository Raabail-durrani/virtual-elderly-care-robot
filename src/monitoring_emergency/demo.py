"""Demo window. Keys: F fall, S SOS, O I'm OK, A acknowledge, M move.
The red SOS button can also be clicked."""
import pygame
from monitoring import EmergencyEngine, Config

pygame.init()
screen = pygame.display.set_mode((760, 460))
pygame.display.set_caption("Emergency Engine Demo")
font = pygame.font.SysFont(None, 26)
big = pygame.font.SysFont(None, 44)
clock = pygame.time.Clock()
engine = EmergencyEngine(Config(inactivity_limit=20, inactivity_wait=6,
                                fall_wait=5, caregiver_wait=8))
button = pygame.Rect(600, 20, 140, 80)
COLORS = {"NORMAL": (60, 190, 100), "CHECKING": (240, 180, 40), "ALERTING": (230, 70, 70)}
KEYS = {pygame.K_f: engine.fall, pygame.K_s: engine.sos, pygame.K_o: engine.user_ok,
        pygame.K_a: engine.acknowledge, pygame.K_m: engine.activity}


def text(value, pos, f=font, color=(235, 235, 235)):
    screen.blit(f.render(value, True, color), pos)


running = True
while running:
    now = pygame.time.get_ticks() / 1000
    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        elif ev.type == pygame.KEYDOWN and ev.key in KEYS:
            KEYS[ev.key](now)
        elif ev.type == pygame.MOUSEBUTTONDOWN and button.collidepoint(ev.pos):
            engine.sos(now)
    engine.tick(now)

    screen.fill((28, 30, 38))
    text(f"State: {engine.state.value}", (20, 20), big, COLORS[engine.state.value])
    if engine.deadline is None:
        left = engine.cfg.inactivity_limit - (now - engine.last_activity)
        text(f"Inactivity check in {left:.0f}s", (20, 70))
    else:
        text(f"{engine.reason}: attempt {engine.attempt}, next step in "
             f"{engine.deadline - now:.0f}s", (20, 70))
    pygame.draw.rect(screen, (210, 40, 40), button, border_radius=14)
    text("SOS", (640, 46), big)
    text("F = fall   S = SOS   O = I'm OK   A = caregiver ack   M = move", (20, 115))
    for i, e in enumerate(engine.log[-11:]):
        text(f"{e.time:6.1f}s  {e.kind:<11} {e.level:<9} {e.message}", (20, 160 + i * 26))
    pygame.display.flip()
    clock.tick(30)
pygame.quit()
