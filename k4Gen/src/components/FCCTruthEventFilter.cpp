#include <Gaudi/Accumulators.h>
#include <Gaudi/PluginService.h>
#include <Gaudi/Property.h>
#include <GaudiKernel/MsgStream.h>
#include <TInterpreter.h>
#include <edm4hep/MCParticleCollection.h>
#include <k4FWCore/FilterPredicate.h>

#include <atomic>
#include <string>

/**
 * @brief Select generator-level events using a rule defined in Gaudi steering.
 *
 * The rule is compiled during initialization and evaluated once per event
 * on the input MCParticle collection.
 *
 * @author Pantelis Kontaxakis
 */
class FCCTruthEventFilter final
    : public k4FWCore::FilterPredicate<bool(const edm4hep::MCParticleCollection&)> {
  using Base = k4FWCore::FilterPredicate<bool(const edm4hep::MCParticleCollection&)>;
  using Rule = bool (*)(const edm4hep::MCParticleCollection&);

public:
  FCCTruthEventFilter(const std::string& name, ISvcLocator* svcLoc)
      : Base(name, svcLoc, KeyValue("InputCollection", {"MCParticles"})) {}

  StatusCode initialize() override {
    const auto sc = Base::initialize();
    if (sc.isFailure()) {
      return sc;
    }

    // Each configured instance declares its own function in the shared interpreter.
    static std::atomic<unsigned long> nextId{0};
    const auto symbol = "fccPilotTruthRule" + std::to_string(nextId++);
    const std::string code =
        "#include <edm4hep/MCParticleCollection.h>\n"
        "#include <algorithm>\n#include <cmath>\n"
        "bool " + symbol + "(const edm4hep::MCParticleCollection& particles) {\n"
        "return (" + m_expression.value() + ");\n}";
    if (!gInterpreter->Declare(code.c_str())) {
      error() << "Could not compile Expression: " << m_expression.value() << endmsg;
      return StatusCode::FAILURE;
    }

    TInterpreter::EErrorCode errorCode = TInterpreter::kNoError;
    const auto address = gInterpreter->ProcessLineSynch(("&" + symbol).c_str(), &errorCode);
    if (errorCode != TInterpreter::kNoError || !address) {
      error() << "Could not resolve compiled rule " << symbol << endmsg;
      return StatusCode::FAILURE;
    }
    m_rule = reinterpret_cast<Rule>(address);
    return StatusCode::SUCCESS;
  }

  bool operator()(const edm4hep::MCParticleCollection& particles) const override {
    ++m_seen;
    const bool accepted = m_rule(particles);
    if (accepted) {
      ++m_accepted;
    }
    return accepted;
  }

  StatusCode finalize() override {
    info() << "FCC filter counts: seen=" << m_seen.value()
           << " accepted=" << m_accepted.value() << endmsg;
    return Base::finalize();
  }

private:
  Gaudi::Property<std::string> m_expression{this, "Expression", "true",
                                            "C++ boolean expression on the MCParticle collection 'particles'"};
  Rule m_rule{nullptr};
  mutable Gaudi::Accumulators::Counter<> m_seen{this, "Events examined"};
  mutable Gaudi::Accumulators::Counter<> m_accepted{this, "Events accepted"};
};

DECLARE_COMPONENT(FCCTruthEventFilter)
