# MediMate frontend

The [hosted prototype](https://medi-note-rho.vercel.app/) uses this React app and the FastAPI service in the same MediNote repository. Vercel handles the app and forwards /api requests to the Render service before serving the fallback page for browser routes.

## Try it

Choose **Explore demo** to open a temporary workspace with fictional patients. Use **Try sample** to load a transcript or start a recording. Check the transcript before generating a SOAP draft. You can also write a manual note. Review, edit, and approve notes in the workspace, patient profile, or note history. Editing an approved note returns it to draft status.

## Data boundaries

Use only invented information and unique test passwords. This is an evaluation prototype. Local profiles do not provide server authentication. Browser storage holds profiles, password verifiers, patient records, and notes. The demo uses memory only. Clearing browser storage removes local records. Legacy single-profile records are imported on first use. If multiple old profiles shared one list, the old keys are retained without assigning their records to a new owner.

Recordings go to the API host for transcription. The API groups submitted text into sections on the same server. The first draft review can show the input text until the dialog closes. Reference lookups use the API. Co-report searches send drug names to openFDA. No fabricated results are substituted when services fail.

## Development

1. Start the FastAPI service in the sibling backend directory.
2. Copy .env.example to .env.local for the Vite development proxy.
3. Run `npm ci` and `npm run dev`. Open the local URL shown by Vite.
4. Run `npm run lint`, `npm test` and `npm run build` before releasing.

## Hosting

The Vercel project root is medimate-frontend. Render builds backend/Dockerfile from the backend directory. It creates a SQLite FTS5 index from the bundled reference documents and runs a CPU version of Whisper on the API host. The standard desktop backend setup can still use ChromaDB. MiniLM runs on the server without a hosted inference key. Confirm the API revision and index counts using /api/health after a deployment.

## Artwork

The [sunset illustration](public/sunset.webp) was created using the built-in image generation tool, then encoded as WebP. The [generation prompts](../docs/illustration.md) are available for future updates.
