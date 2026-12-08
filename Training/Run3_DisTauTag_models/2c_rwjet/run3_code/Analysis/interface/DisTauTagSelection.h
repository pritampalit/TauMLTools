#pragma once

#include "TauMLTools/Analysis/interface/GenLepton.h"
#include "TauMLTools/Analysis/interface/AnalysisTypes.h"
#include "TauMLTools/Core/interface/AnalysisMath.h"
#include "TauMLTools/Core/interface/exception.h"
#include "TauMLTools/Core/interface/EnumNameMap.h"

namespace JetTypeSelection {

static const double jet_pt = 20; //GeV
static const double jet_eta = 2.4;

static const double genJet_pt = 20; //GeV
static const double genJet_eta = 2.4;

static const double gen_disp_tau_pt = 20; //GeV
static const double gen_disp_z = 100; //cm, tracker acceptance from (0,0,0)
static const double gen_disp_rho = 50; //cm, tracker acceptance from (0,0,0)
static const double genLepton_jet_disp_dR = 0.4;

static const double gen_prom_tau_pt = 20; //GeV
static const double gen_prom_d = 1e-4; //cm (1 um), 3D distance of tau production vertex from the HSV (genParticle 0)
static const double genLepton_jet_prom_dR = 0.4;

// tau -> e/mu: NOT used since 2026-11-09 (as in Run 2); gen_lep_pt / genLepton_jet_lep_dR kept but unused
static const double gen_lep_pt = 20; //GeV
static const double genLepton_jet_lep_dR = 0.4;

}

namespace analysis {

  enum class JetType { jet = 0, promtau = 1, disptau = 2 };

ENUM_NAMES(JetType) = {
    { JetType::jet, "jet" },
    { JetType::promtau, "promtau" },
    { JetType::disptau, "disptau" },
};

  // Run 3 (2026-10-29): prompt / displaced split by d = |tau production vertex - HSV| (gen, 3D) instead of
  // the absolute boxes (backup: DisTauTagSelection.h.boxes_bak_20261029). Displaced also needs the tracker acceptance.
  // tau -> e/mu: not used (2026-11-09, as in Run 2).
  std::optional<JetType> GetJetType(const tau_tuple::Tau& tau, const bool enable_pu_jets = false,const bool take_all_taus = false) {

    using GTGenLeptonKind = reco_tau::gen_truth::GenLepton::Kind;

    if( tau.jet_index >= 0 &&
        tau.jet_pt > JetTypeSelection::jet_pt &&
        std::abs(tau.jet_eta) < JetTypeSelection::jet_eta  )
      {
        const bool is_tauh = tau.genLepton_kind == static_cast<int>(GTGenLeptonKind::TauDecayedToHadrons);
        const bool is_taulep = tau.genLepton_kind == static_cast<int>(GTGenLeptonKind::TauDecayedToElectron) ||
                               tau.genLepton_kind == static_cast<int>(GTGenLeptonKind::TauDecayedToMuon);

        if( is_tauh || is_taulep )
          {
            reco_tau::gen_truth::GenLepton genLeptons =
              reco_tau::gen_truth::GenLepton::fromRootTuple(
                                                            tau.genLepton_lastMotherIndex,
                                                            tau.genParticle_pdgId,
                                                            tau.genParticle_mother,
                                                            tau.genParticle_charge,
                                                            tau.genParticle_isFirstCopy,
                                                            tau.genParticle_isLastCopy,
                                                            tau.genParticle_pt,
                                                            tau.genParticle_eta,
                                                            tau.genParticle_phi,
                                                            tau.genParticle_mass,
                                                            tau.genParticle_vtx_x,
                                                            tau.genParticle_vtx_y,
                                                            tau.genParticle_vtx_z);
            auto vertex = genLeptons.lastCopy().vertex;
            auto visible_p4 = genLeptons.visibleP4();

            if( std::abs(genLeptons.lastCopy().pdgId) != 15 )
              throw exception("Error GetJetType: last copy of genLeptons is not tau.");

            ROOT::Math::LorentzVector<ROOT::Math::PtEtaPhiM4D<double>> jet_p4
              ( tau.jet_pt, tau.jet_eta, tau.jet_phi, tau.jet_mass );
            double dR = ROOT::Math::VectorUtil::DeltaR(jet_p4, visible_p4);

            // 2026-11-09 (user): tau -> e/mu not used (as in Run 2); was JetType::jet if vis pt > gen_lep_pt and dR < genLepton_jet_lep_dR
            if( is_taulep ) return std::nullopt;

            // HSV = vertex of genParticle 0 of the genLepton record
            const double d = std::sqrt( std::pow(vertex.x() - tau.genParticle_vtx_x.at(0), 2) +
                                        std::pow(vertex.y() - tau.genParticle_vtx_y.at(0), 2) +
                                        std::pow(vertex.z() - tau.genParticle_vtx_z.at(0), 2) );

            if( d < JetTypeSelection::gen_prom_d )
              {
                if( visible_p4.pt() > JetTypeSelection::gen_prom_tau_pt &&
                    dR < JetTypeSelection::genLepton_jet_prom_dR ) return JetType::promtau;
              }
            else if( std::abs(vertex.z()) < JetTypeSelection::gen_disp_z &&
                     std::abs(vertex.rho()) < JetTypeSelection::gen_disp_rho &&
                     visible_p4.pt() > JetTypeSelection::gen_disp_tau_pt &&
                     dR < JetTypeSelection::genLepton_jet_disp_dR ) return JetType::disptau;
          }
        else if( tau.genJet_index >= 0 &&
                 (tau.genLepton_kind <= 0 || tau.genLepton_kind == static_cast<int>(GenLeptonMatch::NoMatch)) &&
                 tau.genJet_pt > JetTypeSelection::genJet_pt &&
                 std::abs(tau.genJet_eta) < JetTypeSelection::genJet_eta )
          return JetType::jet;
      }
    return std::nullopt;

 }
} // namespace analysis
