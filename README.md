# AURA-OS - Autonomous Universal Reasoning Assistant

AURA-OS is a modular, perception-driven autonomous OS and web assistant for Windows and browser environments. Instead of brittle site-specific selectors or hardcoded screen coordinates, AURA-OS perceives live interfaces through Windows UI Automation (UIA), ARIA accessibility trees, OCR, and Set-of-Marks (SoM) visual bounding-box grounding, orchestrating multi-agent DAG plans with human-in-the-loop safety gates.

## Core Architecture
- Cognitive Planning & DAG Orchestration (core/planning/, core/orchestration/): Decomposes natural-language goals into dependency-ordered subtasks with bounded reflexive replanning.
- Multi-Provider LLM Gateway (core/model_router/): Built on LiteLLM with automatic fallback cascading across Gemini, Groq, OpenRouter, OpenAI, Anthropic, Mistral, and local Ollama models.
- Universal Desktop & Vision Grounding (agents/computer/, tools/computer/, tools/vision/): Dynamic Start Menu app discovery/focus, live Win32 UIA control inspection, foreground window capture, Set-of-Marks visual annotation, and ScreenDeltaVerifier reflexive retries.
- Universal Browser Agent (agents/browser/, tools/browser/): Persistent Playwright sessions driven by ARIA accessibility snapshots, scroll/wait primitives, and Set-of-Marks viewport grounding.
- Autonomous Coding & Memory (agents/coding/, memory/): Isolated workspace/code script generation/execution, episodic session history, and persistent ProceduralMemory skill recall.
- Duplex Voice & Command Cockpit (aura/voice/, aura/api/, apps/web/): FastAPI WebSocket streaming (/ws/commands, /ws/voice), RMS Voice Activity Detection, faster-whisper STT, human-in-the-loop approval gates, and a Next.js live execution cockpit.

## Quickstart (Windows)
1. Configure .env with DEFAULT_MODEL, FALLBACK_MODELS, and at least one API key (e.g. GEMINI_API_KEY or OPENROUTER_API_KEY).
2. Launch the full stack: .\scripts\start_aura.ps1
3. Backend API: http://127.0.0.1:8000 | Next.js Cockpit: http://localhost:3000
4. Run verification tests: pytest -v and python scripts\smoke_test.py
