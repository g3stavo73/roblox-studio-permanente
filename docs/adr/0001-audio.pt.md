# ADR 0001 — Sem áudio no MVP

[English](0001-audio.md) · **Português**

- **Status:** aceito
- **Data:** 2026-12-13
- **Contexto:** [whats-missing.pt.md](../whats-missing.pt.md), item 4.7

## Contexto

A VM de referência não tem saída de áudio e o caminho de tela usa noVNC
(websockify + x11vnc). O protocolo RFB do VNC não transporta áudio; o noVNC
também não expõe canal de áudio. Fazer o Studio tocar som exigiria uma segunda
pilha (PulseAudio no guest + captura + transporte WebRTC/HTTP separado) e um
cliente que sincronize áudio com o vídeo.

O uso principal é editar scripts e montar cenas leves. O áudio não bloqueia
login, edição, salvamento ou build.

## Decisão

O MVP não suporta áudio. O Studio fica mudo, e isso é registrado como limite
conhecido em vez de promessa pendente.

## Consequências

- Menos um processo, uma porta e uma superfície de ataque.
- Nenhum código de áudio para manter ou testar nesta VM.
- Quem precisar de áudio usa a máquina local com saída de som, ou espera uma
  solução WebRTC.

## Alternativas consideradas

| Alternativa | Por que não agora |
|---|---|
| PulseAudio + módulo VNC | RFB não leva áudio; precisaria de transporte separado |
| Sunshine/Moonlight (WebRTC) | Troca noVNC por streaming com GPU/encoder; a VM não tem GPU |
| Áudio via servidor HTTP separado | Sincronização com vídeo e autenticação viram outro projeto |
| Desligar áudio no Wine | Não resolve nada; o Studio continua mudo |

## Critério para revisitar

Reabrir esta decisão se:

1. houver host com GPU e um caminho WebRTC (Sunshine/Moonlight) validado; ou
2. o noVNC passar a suportar áudio de forma estável; ou
3. alguém precisar de áudio para um caso de uso concreto e aceitar o custo de
   manter a segunda pilha.
