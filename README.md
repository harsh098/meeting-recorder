# Meeting Recorder

Linux GTK desktop app for voice notes and meeting capture. No browser, Electron, or Rust. Record only with participants’ consent.

## Install

Download `MeetingRecorder-x86_64.flatpak` from [GitHub Releases](https://github.com/harsh098/meeting-recorder/releases).

```sh
flatpak remote-add --user --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user --bundle ./MeetingRecorder-x86_64.flatpak
flatpak run io.github.harsh098.MeetingRecorder
```

On GNOME Wayland, use Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts and set the command to `flatpak run io.github.harsh098.MeetingRecorder`. It opens or focuses the app, without starting capture.

## Use

- **Voice note:** record the default microphone. **Meeting:** uses the same mic and optionally mixes in a PipeWire/PulseAudio sink monitor. For a physical meeting leave system audio off. System audio includes any sound played through the selected sink. If the default monitor differs from the desired one, find its name with `pactl list short sources` on the host and set it in the app.
- Follow the live **Transcript** while recording. The local Silero worker skips silence and sends detected speech to Whisper after about 600 ms of quiet, with 256 ms of pre-roll and a 15-second cap for continuous speech. **Stop recording** saves the full WAV and flushes remaining speech. If either backend fails, use **Re-transcribe** on the saved recording.
- **Label speakers** runs diarization on an existing recording and puts the result in the **Speakers** tab and `speakers.txt`. It leaves the original transcript intact.
- Choose a style before clicking **Summarize**. Meetings offer **Overview**, **Key points**, and **Meeting minutes**. Voice notes offer **Clean note**, **Takeaways**, and **Checklist**. The first style in each list is the default. Long transcripts are condensed into one summary rather than separate summaries per clip.
- Saved files: `~/.var/app/io.github.harsh098.MeetingRecorder/data/sessions/`. No automatic uploads or analytics. Audio and transcripts are sent only to the endpoints you configure when processing is requested.

## Endpoint settings

Defaults: Whisper `http://127.0.0.1:8178/v1`; Ollama `http://127.0.0.1:11434/v1` and `qwen2.5:0.5b`. On Bluefin you can instead use `https://whisper.platform.home.arpa/v1` and `https://ollama.platform.home.arpa/v1`; paste the homelab CA certificate (not a private key) into the CA field. Other hosts must be able to reach the configured services.
On first launch the setup panel opens automatically. Review the endpoints and save them; reopen the panel to change them later.

## Speaker diarization

The Flatpak uses a separate CPU worker on the same host. Install [uv](https://docs.astral.sh/uv/), then run from a checkout of this repo:

```sh
venv="$HOME/.local/share/meeting-recorder/diarization-venv"
uv venv --python 3.12 "$venv"
uv pip install --python "$venv/bin/python" --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchaudio==2.8.0
uv pip install --python "$venv/bin/python" pyannote.audio==4.1.1 torchcodec==0.7.0 torch==2.8.0 torchaudio==2.8.0 silero-vad==6.2.0
```

The same local worker serves Silero VAD and speaker diarization. When upgrading, install the updated worker script as shown below and restart `meeting-diarization.service`.

Accept the [Community-1 model terms](https://huggingface.co/pyannote/speaker-diarization-community-1), then run the host setup from a desktop terminal:

```sh
install -Dm644 diarize_worker.py "$(dirname "$venv")/diarize_worker.py"
install -Dm644 systemd/meeting-diarization.service "$HOME/.config/systemd/user/meeting-diarization.service"
loginctl enable-linger "$USER"
"$venv/bin/python" setup_pyannote.py
curl -fsS http://127.0.0.1:8181/health
```

Setup prompts privately for a read token and optionally an HTTP(S) proxy URL for the Hugging Face download (`HTTPS_PROXY`). It saves the token in the desktop Secret Service keyring and validates the pinned snapshot before activating it. Re-run setup to reuse or replace the token. Neither the proxy nor the keyring is needed at boot.

When the worker reports ready, select a recording and click **Label speakers**. The worker accepts recordings up to two hours at `127.0.0.1:8181`; it does not send audio to Hugging Face. You can pass `--model-dir` to use a previously downloaded Community-1 snapshot. Whisper must support `verbose_json` timestamps. Speaker numbers are per recording, not identities. For meetings captured as one mix, overlapping speech can produce uncertain or incorrect labels.
