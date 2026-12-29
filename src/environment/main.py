"""Virtual home ka demo. Run: python main.py"""
import pygame
from environment import (HomeEnvironment, WIDTH, HEIGHT, ROOMS, DOCK, TARGETS,
                         FURNITURE_ITEMS, WALL, OBSTACLE)

CELL, BAR = 36, 40


def rect(x, y, w=1, h=1):
    return pygame.Rect(x * CELL, y * CELL, w * CELL, h * CELL)


def draw(screen, font, env, show_grid, message):
    screen.fill((238, 232, 220))
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if env.grid[y][x] == WALL:
                pygame.draw.rect(screen, (60, 60, 70), rect(x, y))
            elif env.grid[y][x] == OBSTACLE:
                pygame.draw.rect(screen, (200, 60, 50), rect(x, y).inflate(-8, -8))
    for name, item in FURNITURE_ITEMS.items():
        pygame.draw.rect(screen, (160, 120, 85), rect(*item).inflate(-4, -4))
        label = font.render(name, True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=rect(*item).center))
    pygame.draw.rect(screen, (40, 160, 90), rect(*DOCK).inflate(-4, -4))
    screen.blit(font.render("Dock", True, (20, 20, 20)), rect(DOCK[0] + 1, DOCK[1]).move(2, 10))
    for name, (x, y) in TARGETS.items():
        pygame.draw.circle(screen, (50, 110, 200), rect(x, y).center, 6)
        label = font.render(name, True, (30, 30, 30))
        screen.blit(label, label.get_rect(center=(rect(x, y).centerx, rect(x, y).centery + 24)))
    if show_grid:
        for x in range(WIDTH + 1):
            pygame.draw.line(screen, (180, 180, 180), (x * CELL, 0), (x * CELL, HEIGHT * CELL))
        for y in range(HEIGHT + 1):
            pygame.draw.line(screen, (180, 180, 180), (0, y * CELL), (WIDTH * CELL, y * CELL))
    pygame.draw.rect(screen, (30, 30, 36), (0, HEIGHT * CELL, WIDTH * CELL, BAR))
    screen.blit(font.render(message, True, (255, 255, 255)), (10, HEIGHT * CELL + 12))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH * CELL, HEIGHT * CELL + BAR))
    pygame.display.set_caption("Virtual Elderly-Care Home")
    font, clock = pygame.font.SysFont("arial", 16), pygame.time.Clock()
    env, show_grid, running = HomeEnvironment(), False, True
    message = "Left click: obstacle | Right click: hatao | D: random | G: grid | R: reset | S: save"
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.MOUSEBUTTONDOWN:
                cell = (e.pos[0] // CELL, e.pos[1] // CELL)
                if e.button == 1 and env.add_obstacle(cell):
                    message = f"Obstacle add: {cell} ({env.room_of(cell)})"
                elif e.button == 3 and env.remove_obstacle(cell):
                    message = f"Obstacle remove: {cell}"
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_d:
                    message = f"Random obstacle: {env.add_random_obstacle()}"
                elif e.key == pygame.K_g:
                    show_grid = not show_grid
                elif e.key == pygame.K_r:
                    env.reset()
                    message = "Map reset"
                elif e.key == pygame.K_s:
                    env.to_json()
                    message = "map.json save ho gaya"
        draw(screen, font, env, show_grid, message)
        pygame.display.flip()
        clock.tick(30)
    pygame.quit()


if __name__ == "__main__":
    main()
