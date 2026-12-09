"""Run the generator-level skim for each rule on the same twelve input events."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    options = tests.parent / "options" / "functionalEventFilter.py"
    with TemporaryDirectory(prefix="k4gen-filter-") as work:
        input_path = Path(work) / "input.root"
        subprocess.run([sys.executable, tests / "make_filter_fixture.py", input_path], check=True)

        for rule in ("all", "stable_muon", "z_mumu", "none"):
            output_path = Path(work) / f"{rule}.root"
            log_path = Path(work) / f"{rule}.log"
            env = dict(os.environ, FCC_FILTER_INPUT=str(input_path),
                       FCC_FILTER_OUTPUT=str(output_path), FCC_FILTER_RULE=rule,
                       FCC_FILTER_COLLECTION="MCParticles")
            env.pop("FCC_FILTER_DELPHES_CARD", None)
            env.pop("FCC_FILTER_DELPHES_OUTPUT_SETTINGS", None)
            try:
                with log_path.open("w") as log:
                    subprocess.run(["k4run", options, "-n", "12"], env=env, cwd=work, stdout=log,
                                   stderr=subprocess.STDOUT, check=True)
                subprocess.run([sys.executable, tests / "check_functional_event_filter.py",
                                input_path, output_path, rule, "--log", log_path], check=True)
            except subprocess.CalledProcessError:
                print(log_path.read_text(errors="replace"), file=sys.stderr)
                raise


if __name__ == "__main__":
    main()
