"""Skim generator-level EDM4hep events with a Gaudi filter.

For example, set FCC_FILTER_INPUT=input.root, FCC_FILTER_OUTPUT=skim.root and
FCC_FILTER_RULE=stable_muon in the environment, then run k4run on this file.
The predicate examines the full MCParticles collection and returns one decision
per event. Place detector algorithms after the filter in the same sequencer
to run them on accepted events. To enable the example Delphes step, set both
FCC_FILTER_DELPHES_CARD and FCC_FILTER_DELPHES_OUTPUT_SETTINGS to the paths of
the detector card and output configuration. The default rule accepts all events.
"""

import os
from pathlib import Path

from Configurables import EventCounter, EventDataSvc, FCCTruthEventFilter, Gaudi__Sequencer
from Gaudi.Configuration import INFO, VERBOSE
from k4FWCore import ApplicationMgr, IOSvc

# These are example event-level physics rules, defined entirely in steering.
# The compiled function receives the complete truth collection as "particles".
RULES = {
    "all": "true",
    "none": "false",
    "stable_muon": """
        std::any_of(particles.begin(), particles.end(), [](const auto& p) {
            const auto v = p.getMomentum();
            return std::abs(p.getPDG()) == 13 && p.getGeneratorStatus() == 1
                && std::hypot(v.x, v.y) >= 5.0;
        })
    """,
    "z_mumu": """
        std::any_of(particles.begin(), particles.end(), [](const auto& p) {
            if (std::abs(p.getPDG()) != 23) return false;
            bool minus = false;
            bool plus = false;
            for (const auto d : p.getDaughters()) {
                minus = minus || d.getPDG() == 13;
                plus = plus || d.getPDG() == -13;
            }
            return minus && plus;
        })
    """,
}

rule_name = os.environ.get("FCC_FILTER_RULE", "all")
if rule_name not in RULES:
    raise ValueError(f"Unknown FCC_FILTER_RULE {rule_name!r}. Choose from {', '.join(RULES)}")

input_path = Path(os.environ["FCC_FILTER_INPUT"]).resolve()
output_path = Path(os.environ["FCC_FILTER_OUTPUT"]).resolve()
if input_path == output_path:
    raise ValueError("Choose different paths for FCC_FILTER_INPUT and FCC_FILTER_OUTPUT.")
if output_path.exists():
    raise FileExistsError(f"Output already exists: {output_path}. Choose a fresh output path.")

io = IOSvc("IOSvc")
io.Input = [str(input_path)]
io.Output = str(output_path)

collection = os.environ.get("FCC_FILTER_COLLECTION", "MCParticles")
selection = FCCTruthEventFilter(
    "FCCSelection",
    InputCollection=collection,
    Expression=" ".join(RULES[rule_name].splitlines()).strip(),
)
members = [selection]
detector_card = os.environ.get("FCC_FILTER_DELPHES_CARD")
output_settings = os.environ.get("FCC_FILTER_DELPHES_OUTPUT_SETTINGS")
if bool(detector_card) != bool(output_settings):
    raise ValueError("Set both FCC_FILTER_DELPHES_CARD and FCC_FILTER_DELPHES_OUTPUT_SETTINGS.")
if detector_card:
    from Configurables import k4SimDelphesAlg

    sim = k4SimDelphesAlg("FCCDelphes")
    sim.DelphesCard = str(Path(detector_card).resolve(strict=True))
    sim.DelphesOutputSettings = str(Path(output_settings).resolve(strict=True))
    sim.GenParticles.Path = collection
    sim.OutputLevel = VERBOSE
    members.append(sim)
members.append(EventCounter("FCCDownstream", Frequency=0))
gate = Gaudi__Sequencer(
    "FCCAcceptedPath",
    Members=members,
    Sequential=True,
    ModeOR=False,
    ShortCircuit=True,
)

ApplicationMgr(
    TopAlg=[gate],
    EvtSel="NONE",
    EvtMax=-1,
    ExtSvc=[EventDataSvc("EventDataSvc")],
    OutputLevel=INFO,
)
