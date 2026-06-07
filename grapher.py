import io
import queue
import threading
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
import pygame

_TRAIT_COLORS = {
    "speed":      "#4FC3F7",
    "size":       "#81C784",
    "aggression": "#E57373",
    "vision":     "#FFD54F",
    "fat":        "#CE93D8",
}

_W, _H = 800, 600


class Grapher:
    def __init__(self):
        self._chart_window = pygame.Window("Evolution Sim — Charts", size=(_W, _H))
        self._chart_surface = self._chart_window.get_surface()
        self._queue = queue.Queue(maxsize=1)   # always holds at most the latest snapshot
        self._pending_buf = None
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._render_loop, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ #
    # called from main thread

    def update(self, sim):
        """Queue the latest sim state for rendering. Drops stale snapshots automatically."""
        snapshot = self._snapshot(sim)
        try:
            self._queue.put_nowait(snapshot)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(snapshot)

    def flush(self):
        """Apply any finished render to the chart window. Call every frame from main thread."""
        with self._lock:
            buf = self._pending_buf
            self._pending_buf = None
        if buf:
            surf = pygame.image.load(buf, "chart.png")
            self._chart_surface.blit(surf, (0, 0))
            self._chart_window.flip()

    def close(self):
        self._queue.put(None)   # shutdown signal
        self._chart_window.destroy()

    # ------------------------------------------------------------------ #
    # background thread

    def _snapshot(self, sim):
        return {
            "history":    list(sim.history),
            "generation": sim.generation,
            "creatures":  [(dict(c.genome), sim.generation - c.born_gen) for c in sim.creatures],
        }

    def _render_loop(self):
        fig = Figure(figsize=(_W / 100, _H / 100), dpi=100)
        fig.patch.set_facecolor("#111111")
        axes = fig.subplots(2, 2)

        while True:
            snapshot = self._queue.get()
            if snapshot is None:
                break
            buf = self._draw(snapshot, fig, axes)
            with self._lock:
                self._pending_buf = buf

    def _draw(self, data, fig, axes):
        for ax in axes.flat:
            ax.cla()
            ax.set_facecolor("#1e1e1e")
            ax.tick_params(colors="grey")
            ax.xaxis.label.set_color("grey")
            ax.yaxis.label.set_color("grey")
            ax.title.set_color("white")

        history   = data["history"]
        creatures = data["creatures"]

        if history:
            gens        = [r[0] for r in history]
            populations = [r[1] for r in history]
            speeds      = [r[3] for r in history]
            sizes       = [r[4] for r in history]
            aggression  = [r[5] for r in history]
            visions     = [r[6] for r in history]
            fats        = [r[7] for r in history]
            mean_ages   = [r[8] for r in history]
            d_starv     = [r[9]  for r in history]
            d_combat    = [r[10] for r in history]
            d_senes     = [r[11] for r in history]

            ax = axes[0, 0]
            ax.set_title("Mean Traits over Time", color="white")
            ax.set_xlabel("Snapshot")
            ax.plot(speeds,     label="speed",      color=_TRAIT_COLORS["speed"])
            ax.plot(sizes,      label="size",        color=_TRAIT_COLORS["size"])
            ax.plot(aggression, label="aggression",  color=_TRAIT_COLORS["aggression"])
            ax.plot(visions,    label="vision",      color=_TRAIT_COLORS["vision"])
            ax.plot(fats,       label="fat",         color=_TRAIT_COLORS["fat"])
            ax.set_ylim(0, 1)
            ax.legend(fontsize=8, facecolor="#333", labelcolor="white")

            ax = axes[0, 1]
            ax.set_title("Population over Time", color="white")
            ax.set_xlabel("Snapshot")
            ax.plot(populations, color="#FFFFFF")

        if creatures:
            genomes = [g for g, _ in creatures]
            ages    = [a for _, a in creatures]

            ax = axes[1, 0]
            ax.set_title("Current Trait Distributions", color="white")
            for trait, color in _TRAIT_COLORS.items():
                vals = [g[trait] for g in genomes]
                ax.hist(vals, bins=20, alpha=0.5, color=color, label=trait, range=(0, 1))
            ax.legend(fontsize=8, facecolor="#333", labelcolor="white")

            ax = axes[1, 1]
            ax.set_title("Fat vs Speed (color = age in gens)", color="white")
            ax.set_xlabel("Fat")
            ax.set_ylabel("Speed")
            xs = [g["fat"]   for g in genomes]
            ys = [g["speed"] for g in genomes]
            ax.scatter(xs, ys, c=ages, cmap="plasma", s=12, alpha=0.7)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)

        fig.tight_layout(rect=[0, 0, 1, 1])
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
        buf.seek(0)
        return buf
