import pygame
import config

_PANEL_H = 45
_BG = (15, 15, 20)
_PANEL_BG = (22, 22, 32)
_FOOD_COLOR = (80, 200, 80)


def _creature_color(genome):
    r = int(genome["aggression"] * 220)
    g = int(genome["size"] * 180)
    b = int(genome["speed"] * 220)
    return (r, g, b)


def _vorak_color(genome):
    r = int(160 + genome["aggression"] * 80)
    g = int(10  + genome["speed"]      * 30)
    b = int(10  + genome["size"]       * 20)
    return (r, g, b)


class _Button:
    def __init__(self, label, x, y, w=72, h=30):
        self.label = label
        self.rect = pygame.Rect(x, y, w, h)

    def draw(self, surface, font, active=False):
        col = (55, 95, 55) if active else (38, 38, 52)
        pygame.draw.rect(surface, col, self.rect, border_radius=5)
        pygame.draw.rect(surface, (80, 80, 105), self.rect, 1, border_radius=5)
        txt = font.render(self.label, True, (220, 220, 220))
        surface.blit(txt, txt.get_rect(center=self.rect.center))

    def hit(self, pos):
        return self.rect.collidepoint(pos)


class _Camera:
    def __init__(self, sw, sh):
        self.cx = config.WORLD_WIDTH / 2
        self.cy = config.WORLD_HEIGHT / 2
        self.zoom = 1.0
        self._clamp(sw, sh)

    def world_to_screen(self, wx, wy, sw, sh):
        return (
            int((wx - self.cx) * self.zoom + sw / 2),
            int((wy - self.cy) * self.zoom + sh / 2),
        )

    def screen_to_world(self, sx, sy, sw, sh):
        return (
            (sx - sw / 2) / self.zoom + self.cx,
            (sy - sh / 2) / self.zoom + self.cy,
        )

    def pan(self, dx, dy, sw, sh):
        self.cx -= dx / self.zoom
        self.cy -= dy / self.zoom
        self._clamp(sw, sh)

    def zoom_at(self, sx, sy, factor, sw, sh):
        wx, wy = self.screen_to_world(sx, sy, sw, sh)
        self.zoom *= factor
        self._clamp(sw, sh)
        wx2, wy2 = self.screen_to_world(sx, sy, sw, sh)
        self.cx += wx - wx2
        self._clamp(sw, sh)

    def _clamp(self, sw, sh):
        # floor zoom so the world always fills the viewport — no black borders
        min_zoom = max(sw / config.WORLD_WIDTH, sh / config.WORLD_HEIGHT)
        self.zoom = max(min_zoom, min(14.0, self.zoom))
        # clamp pan so camera never peeks outside world bounds
        half_w = sw / 2 / self.zoom
        half_h = sh / 2 / self.zoom
        self.cx = max(half_w, min(config.WORLD_WIDTH  - half_w, self.cx))
        self.cy = max(half_h, min(config.WORLD_HEIGHT - half_h, self.cy))


class Renderer:
    _SPEEDS = [0.5, 1, 2, 5, 10, 20]

    def __init__(self):
        pygame.init()
        sw, sh = pygame.display.get_desktop_sizes()[0]
        self.screen = pygame.display.set_mode(
            (sw, sh - 48),   # leave room for taskbar
            pygame.RESIZABLE,
        )
        pygame.display.set_caption("Evolution Sim")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("monospace", 14)
        sim_h = self.screen.get_height() - _PANEL_H
        self.camera = _Camera(self.screen.get_width(), sim_h)
        self.paused = False
        self.speed = config.SPEED_MULTIPLIER
        self._drag_last = None
        self._buttons = {}

    # ------------------------------------------------------------------ #

    def draw(self, sim):
        sw = self.screen.get_width()
        sim_h = self._sim_h()

        self.screen.fill(_BG)
        sim_surf = self.screen.subsurface((0, 0, sw, sim_h))

        # food
        food_r = max(2, int(3 * self.camera.zoom))
        for food in sim.world.food:
            sx, sy = self.camera.world_to_screen(food[0], food[1], sw, sim_h)
            if -food_r < sx < sw + food_r and -food_r < sy < sim_h + food_r:
                pygame.draw.circle(sim_surf, _FOOD_COLOR, (sx, sy), food_r)

        # giblits
        for c in sim.creatures:
            sx, sy = self.camera.world_to_screen(c.pos[0], c.pos[1], sw, sim_h)
            r = max(4, int(c.genome["size"] * 8 * self.camera.zoom))
            if -r < sx < sw + r and -r < sy < sim_h + r:
                pygame.draw.circle(sim_surf, _creature_color(c.genome), (sx, sy), r)
                if self.camera.zoom >= 3.0:
                    age = sim.generation - c.born_gen
                    lbl = self.font.render(str(age), True, (200, 200, 200))
                    sim_surf.blit(lbl, (sx + r + 2, sy - 7))

        # voraks — drawn on top, larger, red-toned
        for v in sim.voraks:
            sx, sy = self.camera.world_to_screen(v.pos[0], v.pos[1], sw, sim_h)
            r = max(7, int(v.genome["size"] * 14 * self.camera.zoom))
            if -r < sx < sw + r and -r < sy < sim_h + r:
                pygame.draw.circle(sim_surf, _vorak_color(v.genome), (sx, sy), r)
                pygame.draw.circle(sim_surf, (220, 60, 60), (sx, sy), r, 1)
                if self.camera.zoom >= 3.0:
                    lbl = self.font.render(f"V{v.kills}", True, (255, 150, 150))
                    sim_surf.blit(lbl, (sx + r + 2, sy - 7))

        self._draw_hud(sim_surf, sim)
        self._draw_panel(sw)
        pygame.display.flip()

    def _draw_hud(self, surf, sim):
        lines = [
            f"Gen:    {sim.generation}",
            f"Giblit: {len(sim.creatures)}",
            f"Vorak:  {len(sim.voraks)}",
            f"Food:   {sim.world.food_count}",
            f"Tick:   {sim.tick}",
            f"Zoom:   {self.camera.zoom:.1f}x",
        ]
        for i, line in enumerate(lines):
            s = self.font.render(line, True, (190, 190, 190))
            surf.blit(s, (8, 8 + i * 18))
        if self.paused:
            s = self.font.render("PAUSED", True, (255, 210, 60))
            surf.blit(s, (8, 8 + len(lines) * 18))

    def _draw_panel(self, sw):
        sh = self.screen.get_height()
        panel_y = sh - _PANEL_H
        pygame.draw.rect(self.screen, _PANEL_BG, (0, panel_y, sw, _PANEL_H))
        pygame.draw.line(self.screen, (55, 55, 75), (0, panel_y), (sw, panel_y))

        btn_y = panel_y + 7
        self._buttons = {}

        # pause/resume
        lbl = "▶ Resume" if self.paused else "⏸ Pause"
        btn = _Button(lbl, 10, btn_y, 88, 30)
        btn.draw(self.screen, self.font, active=self.paused)
        self._buttons["pause"] = btn

        # speed buttons
        for i, s in enumerate(self._SPEEDS):
            lbl = f"{s:g}x"
            btn = _Button(lbl, 112 + i * 70, btn_y, 58, 30)
            btn.draw(self.screen, self.font, active=(s == self.speed and not self.paused))
            self._buttons[f"speed_{s}"] = btn

        hint = self.font.render("scroll=zoom  drag=pan  space=pause  esc=quit", True, (80, 80, 100))
        self.screen.blit(hint, hint.get_rect(right=sw - 8, centery=panel_y + _PANEL_H // 2))

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                if event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    idx = self._SPEEDS.index(self.speed) if self.speed in self._SPEEDS else 0
                    self.speed = self._SPEEDS[min(idx + 1, len(self._SPEEDS) - 1)]
                if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    idx = self._SPEEDS.index(self.speed) if self.speed in self._SPEEDS else 0
                    self.speed = self._SPEEDS[max(idx - 1, 0)]

            elif event.type == pygame.MOUSEWHEEL:
                mx, my = pygame.mouse.get_pos()
                if my < self._sim_h():
                    factor = 1.15 if event.y > 0 else 1 / 1.15
                    self.camera.zoom_at(mx, my, factor, self.screen.get_width(), self._sim_h())

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if "pause" in self._buttons and self._buttons["pause"].hit(pos):
                    self.paused = not self.paused
                for s in self._SPEEDS:
                    k = f"speed_{s}"
                    if k in self._buttons and self._buttons[k].hit(pos):
                        self.speed = s
                if pos[1] < self._sim_h():
                    self._drag_last = pos

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._drag_last = None

            elif event.type == pygame.MOUSEMOTION:
                if self._drag_last and event.pos[1] < self._sim_h():
                    dx = event.pos[0] - self._drag_last[0]
                    dy = event.pos[1] - self._drag_last[1]
                    self.camera.pan(dx, dy, self.screen.get_width(), self._sim_h())
                    self._drag_last = event.pos

            elif event.type == pygame.VIDEORESIZE:
                self.camera._clamp(self.screen.get_width(), self._sim_h())

        return True

    def _sim_h(self):
        return self.screen.get_height() - _PANEL_H

    def tick(self, fps=None):
        self.clock.tick(fps or config.FPS)

    def close(self):
        pygame.quit()
