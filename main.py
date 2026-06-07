import argparse
import os
import sys
import config


def parse_args():
    p = argparse.ArgumentParser(description="Evolutionary Simulation")
    p.add_argument("--headless", action="store_true", help="Run without rendering")
    p.add_argument("--speed", type=int, default=1, help="Speed multiplier (visual mode)")
    p.add_argument("--resume", type=int, default=None, metavar="RUN_ID", help="Resume from a saved run")
    return p.parse_args()


def config_dict():
    return {k: getattr(config, k) for k in dir(config) if k.isupper()}


def main():
    args = parse_args()
    config.HEADLESS = args.headless
    config.SPEED_MULTIPLIER = args.speed

    os.makedirs("data", exist_ok=True)

    from database import Database
    from simulation import Simulation

    db = Database()

    resume_snapshots       = None
    resume_vorak_snapshots = None
    if args.resume is not None:
        db.resume_run(args.resume)
        run_id = args.resume
        resume_snapshots       = db.load_snapshots(run_id)
        resume_vorak_snapshots = db.load_vorak_snapshots(run_id)
        print(f"Resuming run {run_id} ({len(resume_snapshots)} giblit generations, {len(resume_vorak_snapshots)} vorak generations loaded)")
    else:
        run_id = db.start_run(config_dict())
        print(f"Started new run {run_id}")

    sim = Simulation(db, run_id, resume_snapshots=resume_snapshots, resume_vorak_snapshots=resume_vorak_snapshots)

    if config.HEADLESS:
        _run_headless(sim)
    else:
        _run_visual(sim)


def _run_headless(sim):
    print("Running headless. Ctrl-C to stop.")
    try:
        while sim.creatures:
            sim.step()
            if sim.tick % (config.TICKS_PER_GENERATION * 10) == 0:
                print(f"  gen={sim.generation:>6}  giblits={len(sim.creatures):>5}  voraks={len(sim.voraks):>4}")
        print(f"Extinction at gen {sim.generation}, tick {sim.tick}.")
    except KeyboardInterrupt:
        pass
    finally:
        sim.stop()
        print("Saved and exited.")


def _run_visual(sim):
    from renderer import Renderer

    renderer = Renderer()
    running = True
    step_acc = 0.0
    try:
        while running:
            if not renderer.paused:
                step_acc += renderer.speed
                while step_acc >= 1.0:
                    sim.step()
                    step_acc -= 1.0

            running = renderer.handle_events()
            renderer.draw(sim)
            renderer.tick()
    except KeyboardInterrupt:
        pass
    finally:
        sim.stop()
        renderer.close()
        print("Saved and exited.")


if __name__ == "__main__":
    main()
