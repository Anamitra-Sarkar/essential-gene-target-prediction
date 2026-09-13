#!/bin/sh
# Downloads the approved checkpoint + feature data from HF Hub before
# starting the server, if MODEL_RELEASE_APPROVED + APPROVED_ARTIFACT_REVISION
# are set. If not approved, starts anyway -- backend/release_gate.py correctly
# fails closed with no model loaded.
set -e

if [ "$MODEL_RELEASE_APPROVED" = "true" ] && [ -n "$APPROVED_ARTIFACT_REVISION" ]; then
  echo "[entrypoint] Downloading approved artifact revision $APPROVED_ARTIFACT_REVISION"
  python3 -c "
import os
import shutil
from huggingface_hub import hf_hub_download

rev = os.environ['APPROVED_ARTIFACT_REVISION']
token = os.environ.get('HF_TOKEN')
repo_id = 'bhumika-tewari-282006/essential-gene-target-prediction'

model_dest = os.environ.get('MODEL_ARTIFACT_PATH', 'artifacts/model.pt')
data_dest = os.environ.get('MODEL_DATA_PATH', 'artifacts/pyg_dataset.pt')

for fname, dest in [('model.pt', model_dest), ('pyg_dataset.pt', data_dest)]:
    p = hf_hub_download(repo_id=repo_id, filename=fname, repo_type='model', revision=rev, token=token)
    os.makedirs(os.path.dirname(dest) or '.', exist_ok=True)
    shutil.copy(p, dest)
    print(f'[entrypoint] {fname} -> {dest}')
"
else
  echo "[entrypoint] No approved release configured; starting in fail-closed abstention mode."
fi

exec uvicorn backend.app:app --host 0.0.0.0 --port "${PORT:-8000}"
