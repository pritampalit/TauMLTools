#!/usr/bin/env python
"""Run 3 (2026-11-04): apply a DisTauTag model to ntuple files and store per-jet predictions.
Based on Evaluation/apply_training.py (Run 2), but without hydra/mlflow writing:
  - model: any saved .tf dir (epoch-10 final, fine-tuned, ...)
  - training cfg + scaling json taken from the mlflow run artifacts (same as training)
  - one .h5 per input file in --out-dir with keys predictions / targets / global_vars / aux
  - rows are 1:1 with the ntuple entries (jets not used by the loader have all-zero predictions)
  - aux = extra branches for the evaluation (dataset_id, evt, pv_z, gen HSV z, genLepton_kind, ...)
Usage: apply_run3.py --model <dir.tf> --run-dir <mlruns/exp/run> --out-dir <dir> [--max-entries N] file1.root [file2.root ...]
"""
import os, sys, argparse, time
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('--model', required=True)
ap.add_argument('--run-dir', required=True, help='mlflow run dir (has artifacts/input_cfg)')
ap.add_argument('--out-dir', required=True)
ap.add_argument('--max-entries', type=int, default=-1)
ap.add_argument('--n-tau', type=int, default=1000)
ap.add_argument('--overwrite', action='store_true')
ap.add_argument('files', nargs='+')
args = ap.parse_args()

REPO = os.path.abspath(os.path.dirname(__file__) + '/../..')
sys.path.insert(0, REPO + '/Training/python')
import yaml, uproot, awkward as ak
import tensorflow as tf
from tensorflow.keras.models import load_model

art = os.path.join(args.run_dir, 'artifacts', 'input_cfg')
with open(f'{art}/training_cfg.yaml') as f:
    training_cfg = yaml.safe_load(f)
setup = training_cfg['Setup']
# same overrides as Run 2 Evaluation/configs/apply_training.yaml
setup.setdefault('pf_jet_daughters_only', False)
setup.setdefault('jet_group_ids', ['none']); setup.setdefault('tau_group_ids', ['none'])  # 2026-11-23: keys added for class_scheme 2class_run2
setup.setdefault('promtau_group_ids', ['none'])  # 2026-11-29: key added for class_scheme 3class_pure (evaluated as 3class: all labels)
setup['dataloader_core'] = setup['dataloader_core'].replace('_v2_main_test3c.h', '_v2_main.h')  # 2026-11-29: never the smoke-test copy
# 2026-11-07: 2-class models (class_scheme != 3class): the loader still returns the 3-class labels (needed for prompt-fake rates);
# the 2 model outputs are stored as node_jet = p0, node_disptau = p1, node_promtau = 0
model_scheme = setup.get('class_scheme', '3class')
if model_scheme == '2class_run2':  # 2026-11-23: trained with {jet, tau}; evaluate with the 3-class labels (weights unused, any valid spectrum)
    setup['tau_types_names'] = {'0': 'jet', '1': 'promtau', '2': 'disptau'}; setup['reweight_target'] = 'disptau'
    setup['spectrum_to_reweight'] = os.environ.get('SPECTRUM_FILE', '/eos/user/p/ppalit4/Exotic/displacetauml/Run3_2024_v2/step4_spectrum_mix/combine_spectrum_mix_run3_v2.root')  # 2026-12-08: env override (file shipped next to the model)
setup['class_scheme'] = '3class'; setup['output_classes'] = 3  # 2026-11-07: key added to the loader; runs before that used the dR cone
# 2026-11-20: INCLUDE_MISMATCHED=1 -> predictions also for jets without a loader label (targets all 0), for Mykyta-style (take_all_taus) signal definitions
setup.update(dict(n_tau=args.n_tau, debug=False, recompute_jet_type=True, prop_y_glob=True, include_mismatched=bool(os.environ.get('INCLUDE_MISMATCHED')),
                  n_globals=5, input_type='ROOT', get_pu_jets=False))
training_cfg['SetupBaseNN'].update(dict(n_batches=-1, n_batches_val=-1, validation_split=0., max_queue_size=1, n_load_workers=1))
training_cfg['GlobalVariables'] = ['jet_pt', 'jet_eta', 'Lrel', 'Lxy', 'Lz']
scaling = [os.path.join(art, f) for f in os.listdir(art) if f.startswith('scaling_params')][0]
print('training cfg:', f'{art}/training_cfg.yaml', '\nscaling:', scaling, '\nmodel:', args.model, flush=True)

import DataLoaderReco
dataloader = DataLoaderReco.DataLoader(training_cfg, scaling)
gen_predict = dataloader.get_predict_generator()
model = load_model(args.model, compile=False)
names = [setup['tau_types_names'][k] for k in sorted(setup['tau_types_names'], key=int)]

AUX = ['run', 'lumi', 'evt', 'dataset_id', 'npv', 'pv_z', 'jet_index', 'jet_pt', 'jet_eta', 'jet_phi',
       'genLepton_kind', 'genLepton_vis_pt', 'genLepton_vis_eta', 'genLepton_vis_phi', 'genJet_index', 'tau_index', 'tau_pt', 'tau_decayMode']

os.makedirs(args.out_dir, exist_ok=True)
for fpath in args.files:
    base = os.path.splitext(os.path.basename(fpath))[0]
    out = os.path.join(args.out_dir, f'{base}_pred.h5')
    if os.path.exists(out) and not args.overwrite:
        print('exists, skip:', out); continue
    t0 = time.time()
    preds, targs, globs = [], [], []
    end = args.max_entries  # for tests: stop after the chunk that passes this many entries
    n_rows = 0
    for (X, y), y_glob, idx, size in gen_predict(fpath):
        yp = np.zeros((size, y.shape[1]), dtype=np.float32)
        yt = np.zeros((size, y.shape[1]), dtype=np.int8)
        yg = np.full((size, y_glob.shape[1]), -999., dtype=np.float32)
        if len(idx):
            o = np.asarray(model.predict_on_batch(X))[:len(idx)]
            if o.shape[1] == 2:  # 2026-11-08: renamed (was "out", overwrote the output path)
                o = np.stack([o[:, 0], np.zeros(len(o), o.dtype), o[:, 1]], axis=1)
            yp[idx] = o
            yt[idx] = np.asarray(y)[:len(idx)]
            yg[idx] = np.asarray(y_glob)[:len(idx)]
        preds.append(yp); targs.append(yt); globs.append(yg)
        n_rows += size
        if end > 0 and n_rows >= end:
            break
    P = np.concatenate(preds); T = np.concatenate(targs); G = np.concatenate(globs)
    if np.isnan(P).any():
        raise RuntimeError(f'NaN in predictions of {fpath}')
    with uproot.open(fpath) as f:
        t = f['taus']
        a = t.arrays(AUX + ['genParticle_vtx_z'], entry_stop=len(P))
    aux = pd.DataFrame({k: ak.to_numpy(a[k]) for k in AUX})
    vz = a['genParticle_vtx_z']
    aux['gen_hsv_z'] = ak.to_numpy(ak.fill_none(ak.firsts(vz), np.nan)).astype(np.float32)  # entry 0 = hard-scatter vertex
    assert len(aux) == len(P), (len(aux), len(P))
    pd.DataFrame(P, columns=[f'node_{n}' for n in names]).to_hdf(out, key='predictions', mode='w', complevel=1, complib='zlib')
    pd.DataFrame(T, columns=[f'node_{n}' for n in names]).to_hdf(out, key='targets', mode='r+', complevel=1, complib='zlib')
    pd.DataFrame(G, columns=training_cfg['GlobalVariables']).to_hdf(out, key='global_vars', mode='r+', complevel=1, complib='zlib')
    aux.to_hdf(out, key='aux', mode='r+', complevel=1, complib='zlib')
    used = int((T.sum(1) > 0).sum())
    print(f'{base}: rows {len(P)}, labelled jets {used}, {time.time()-t0:.0f} s -> {out}', flush=True)
