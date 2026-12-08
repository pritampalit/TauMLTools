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

## How to evaluate (Run 3 input pipeline)

The model must get its inputs from the **Run 3 data loader**, which differs from the one on `master`:
- `pf_jet_daughters_only: True` is applied: only PF candidates that are jet daughters are filled (the `master` loader ignores this key and fills all candidates in dR < 0.5 -> wrong inputs);
- jets with a NaN pt, or a tracked candidate with NaN dz/dxy, are skipped (~1 in 100k jets).
All other Run 3 loader changes (class schemes, reweighting options, extra weights) only matter for training.

Files in this folder:
- `run3_code/`: the Run 3 versions of the files needed to build the inputs and apply the model, at their repository paths:
  `Training/interface/DataLoaderDisTauTag_v2_main.h`, `Training/interface/histogram2d.h`, `Training/python/{DataLoaderBase,DataLoaderReco,config_parse,makeTree}.py`,
  `Analysis/interface/{DisTauTagSelection,GenLepton}.h`, `Evaluation/run3_eval/apply_run3.py`.
  All other files used are identical to `master`.
- `mlflow_run/artifacts/input_cfg/`: the exact training config (`training_cfg.yaml`) and scaling file stored by mlflow at training time; `apply_run3.py` reads them from `--run-dir`.
- `combine_spectrum_mix_run3_v2.root`: (pT, eta) spectrum file the loader needs at start-up (weights are not used in evaluation).

Steps:
```bash
# 1. in a TauMLTools checkout (directory must be named TauMLTools, the C++ includes are "TauMLTools/...")
rsync -a Training/Run3_DisTauTag_models/2c_rwjet/run3_code/ ./
# 2. environment: same as for training (ROOT + TensorFlow + torch + uproot/awkward), e.g. the tau-ml conda env
# 3. apply the model to TauTuple ntuples (one .h5 per input file)
M=Training/Run3_DisTauTag_models/2c_rwjet
SPECTRUM_FILE=$PWD/$M/combine_spectrum_mix_run3_v2.root \
python Evaluation/run3_eval/apply_run3.py --model $M/TauJetTag_2c_rwjet_final.tf --run-dir $M/mlflow_run \
       --out-dir <output dir> file1.root [file2.root ...]
```
Output per input file `<name>_pred.h5`, keys: `predictions` (`node_jet`, `node_disptau` = model tau node, `node_promtau` = 0 for this 2-class model),
`targets` (3-class gen labels jet / prompt tau / displaced tau), `global_vars` (jet_pt, jet_eta, gen Lrel, Lxy, Lz), `aux` (run, lumi, evt, pv_z, gen info, ...).
Rows are 1:1 with the ntuple entries; jets the loader does not use (e.g. pT < 20 GeV, |eta| > 2.3, broken) have all-zero predictions.
Score: D = node_disptau (= 1 - node_jet); compare with the cuts in the table above.
Inputs: TauTuple ntuples produced with the Run 3 2024 setup (`rerunTauReco=displacedTau selector=TauJetTag`).
