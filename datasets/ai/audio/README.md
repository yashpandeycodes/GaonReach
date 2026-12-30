# Sample Audio Reports (`datasets/ai/audio/`)

Place short test voice recordings here for local testing of `backend/app/intelligence/speech/`.

## Guidelines

1. **Supported formats:** `.wav`, `.mp3`, `.m4a`, `.ogg`, `.flac`, `.webm` (max 15 MB by default).
2. **Prioritized languages:** Hindi (`hi`), English (`en`), and mixed Hindi-English (`hi_en`).
3. **Privacy:** Do **not** commit real citizens' personal voice recordings or sensitive information to Git.
4. **Testing:** Automated tests use small synthetic headers and mock providers; sample files are for manual smoke tests only.
