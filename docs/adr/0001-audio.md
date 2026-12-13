# ADR 0001 — No audio in the MVP

**English** · [Português](0001-audio.pt.md)

- **Status:** accepted
- **Date:** 2026-12-13
- **Context:** [whats-missing.md](../whats-missing.md), item 4.7

## Context

The reference VM has no audio output and the screen path uses noVNC
(websockify + x11vnc). The VNC RFB protocol does not carry audio; noVNC does
not expose an audio channel either. Making Studio play sound would require a
second stack (PulseAudio in the guest + capture + a separate WebRTC/HTTP
transport) and a client that synchronizes audio with video.

The main use is editing scripts and building light scenes. Audio does not block
login, editing, saving or building.

## Decision

The MVP does not support audio. Studio stays muted, and this is recorded as a
known limit instead of a pending promise.

## Consequences

- One fewer process, port and attack surface.
- No audio code to maintain or test on this VM.
- Anyone who needs audio uses a local machine with sound output, or waits for a
  WebRTC solution.

## Alternatives considered

| Alternative | Why not now |
|---|---|
| PulseAudio + VNC module | RFB does not carry audio; it would need a separate transport |
| Sunshine/Moonlight (WebRTC) | Replaces noVNC with GPU/encoder streaming; the VM has no GPU |
| Audio through a separate HTTP server | Video sync and authentication become another project |
| Disable audio in Wine | Solves nothing; Studio stays muted |

## Revisit criteria

Reopen this decision if:

1. there is a GPU host and a validated WebRTC path (Sunshine/Moonlight); or
2. noVNC starts supporting audio reliably; or
3. someone needs audio for a concrete use case and accepts the cost of
   maintaining the second stack.
