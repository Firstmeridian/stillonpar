"""Run the RC3 materials with the unmodified, pinned two-pass pilot scorer."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve()
SCORER = HERE.with_name("adjudication_trial.py")
PIN = "d6dc71ae6abe50c3fffaf18edf1f86da27bd3f159696c383f2c19427c74c5eca"


def main():
    if SCORER.is_symlink() or sha256(SCORER.read_bytes()).hexdigest() != PIN:
        raise SystemExit("Use the original frozen scorer in this checkout.")
    spec = spec_from_file_location("rc3_pilot", SCORER)
    driver = module_from_spec(spec)
    spec.loader.exec_module(driver)
    driver.SOURCE = HERE.parents[1] / "acceptance/rc3-adjudication"
    driver.SEED = "202612311"  # First balanced ordering with the UTC date as prefix.
    original_plan = driver.plan

    def plan():
        manifest = original_plan()
        manifest.update(format="rc3-adjudication-1", wrapper_sha256=sha256(HERE.read_bytes()).hexdigest(),
                        primary="Within each delivery, Q(G3) minus Q(S). Descriptive only.",
                        controls="D and P. Report decisions, uncertainty and harms on the same reference.",
                        measurement="No latency or budget ranking without independently matched metering.")
        for name in ("reference-input", "reference-read"):
            manifest["inputs"][name] = driver.digest(driver.load(name))
        return manifest

    driver.plan = plan
    driver.main()


if __name__ == "__main__":
    main()
