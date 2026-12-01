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
- **Stop & transcribe** finalizes a local WAV and sends it in four-minute chunks to a Whisper OpenAI-compatible transcription endpoint. If transcription fails, select the saved recording and use **Transcribe** again.
- **Summarize** sends transcript text, not audio, to the configured Ollama chat model. Whisper does transcription, not text summarization. Long transcripts get section summaries. Review output before relying on it.
- Saved files: `~/.var/app/io.github.harsh098.MeetingRecorder/data/sessions/`. No automatic uploads or analytics. Audio and transcripts are sent only to the endpoints you configure when processing is requested.

## Endpoint settings

Defaults: Whisper `http://127.0.0.1:8178/v1`; Ollama `http://127.0.0.1:11434/v1` and `qwen2.5:0.5b`. On Bluefin you can instead use `https://whisper.platform.home.arpa/v1` and `https://ollama.platform.home.arpa/v1`; paste the homelab CA certificate (not a private key) into the CA field. Other hosts must be able to reach the configured services. This version makes one mixed meeting recording, with no speaker diarization.
