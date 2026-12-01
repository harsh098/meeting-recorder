#!/usr/bin/env python3
"""Download and validate the pinned model using the desktop Secret Service."""
import getpass
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from huggingface_hub import snapshot_download

from diarize_worker import MODEL, REVISION

ROOT = Path.home() / '.local/share/meeting-recorder'
KEY = ['application', 'io.github.harsh098.MeetingRecorder', 'purpose', 'huggingface-model-download']


def main():
    os.environ['PYANNOTE_METRICS_ENABLED'] = '0'
    from pyannote.audio import Pipeline

    saved = subprocess.run(['secret-tool', 'lookup', *KEY], capture_output=True, text=True)
    token = getpass.getpass('Hugging Face read token (Enter to reuse keyring): ').strip() or saved.stdout.strip()
    if not token:
        raise SystemExit('No token supplied. Use a read token with access to Community-1.')
    proxy = input('Optional Hugging Face HTTPS proxy URL (Enter for current environment): ').strip()
    if proxy:
        parsed = urlsplit(proxy)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None:
            raise SystemExit('Enter an HTTP(S) proxy URL without embedded credentials.')
        os.environ['HTTPS_PROXY'] = proxy
        os.environ['HF_HUB_DISABLE_XET'] = '1'
    snapshot = snapshot_download(MODEL, revision=REVISION, token=token,
                                 cache_dir=ROOT / 'model-cache',
                                 allow_patterns=['config.yaml', '**/pytorch_model.bin', 'plda/*.npz'])
    if Pipeline.from_pretrained(snapshot) is None:
        raise SystemExit('The downloaded snapshot could not be loaded.')
    subprocess.run(['secret-tool', 'store', '--label=Meeting Recorder Hugging Face read token', *KEY],
                   input=token, text=True, check=True)
    current = ROOT / 'community-1'
    pending = ROOT / '.community-1.new'
    pending.unlink(missing_ok=True)
    pending.symlink_to(snapshot, target_is_directory=True)
    pending.replace(current)
    # The worker starts without a desktop session and never needs the keyring.
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', '--user', 'enable', 'meeting-diarization.service'], check=True)
    subprocess.run(['systemctl', '--user', 'restart', 'meeting-diarization.service'], check=True)


if __name__ == '__main__':
    main()
