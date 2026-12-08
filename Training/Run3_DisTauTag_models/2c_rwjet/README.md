# Run 3 DisTauTag 2-class model (2c_rwjet)

Displaced tau_h vs jet tagger, ParticleNet, trained on Run 3 2024 MC (Summer24, `RunIII2024Summer24MiniAODv6`).

| | |
|---|---|
| Model | `TauJetTag_2c_rwjet_final.tf` (TensorFlow SavedModel, Keras) |
| Outputs | 2 softmax nodes: `node_jet`, `node_tau`; score D = node_tau = 1 - node_jet |
| Classes | jet = QCD jets only (2024 pT-binned QCD); tau = all tau_h from the 6 displaced stau points (m 100/250/400 GeV, ctau 10/100 cm) |
| Inputs | PF candidates of the jet (jet daughters only, dR < 0.5), features and scaling as in `trainingDisTauTag_2c_rwjet.yaml` + `scaling_params_vDisTauTag_run3_v2_final.json` |
| Reweighting | tau class reweighted to the QCD jet (pT, eta) spectrum (`reweight_target: jet`) |
| Training | 10 epochs, val AUC 0.9983 (mlflow exp 904901205103635706, run 5e94362d3cd246c5860d5a2c7324ec2f) |

Files:
- `trainingDisTauTag_2c_rwjet.yaml`: training config (Setup, input features, class definition)
- `train_v2_2c_rwjet.yaml`: hydra config used to launch the training (`Training_DisTauTag_ParticleNetv2.py`)
- `scaling_params_vDisTauTag_run3_v2_final.json`: input feature scaling (needed to build the inputs)

Working points on D (cut fixed on 2024 ttbar jets, jet pT > 20 GeV, |eta| < 2.3, at the CMS-DP-2024/053 mis-ID values):

| WP | ttbar jet mis-ID | cut on node_tau |
|---|---|---|
| Tight | 6.4e-4 | 0.99591 |
| VTight | 1.8e-4 | 0.99858 |
| VVTight | 4.1e-5 | 0.99951 |

Note: the inputs must be built exactly as in training (Run 3 DisTauTag v2 data loader, `DataLoaderDisTauTag_v2_main.h`, with this config and scaling file).
