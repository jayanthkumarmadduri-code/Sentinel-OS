# SentinelOS Frontend

Electron + React + TypeScript desktop application.

## Tech Stack

- **Electron** — Desktop shell
- **Vite** — Build tooling
- **React 18** — UI framework
- **TypeScript** — Type safety
- **TailwindCSS** — Styling
- **React Router** — Client-side routing
- **ESLint + Prettier** — Code quality

## Getting Started

From the repository root:

```bash
npm install
npm run dev
```

Or from this directory:

```bash
npm install
npm run dev
```

## Scripts

| Script          | Description                    |
|-----------------|--------------------------------|
| `npm run dev`   | Start Electron + Vite dev server |
| `npm run build` | Production Electron build      |
| `npm run build:web` | Web-only production build  |
| `npm run preview` | Preview production build     |
| `npm run lint`  | Run ESLint                     |
| `npm run format`| Run Prettier                   |

## Project Structure

```
frontend/
├── electron/         # Electron main + preload
├── public/           # Static assets
├── src/
│   ├── components/
│   │   ├── chat/     # ChatWindow, MessageBubble, InputBar
│   │   └── layout/   # Sidebar, Header, StatusBar
│   ├── data/         # Mock data
│   ├── layouts/      # App shell layout
│   ├── pages/        # Dashboard, Chat, Memory, Settings
│   ├── router/       # Route definitions
│   ├── styles/       # Global CSS + Tailwind
│   └── types/        # TypeScript interfaces
├── index.html
├── vite.config.ts
├── tailwind.config.js
└── tsconfig.json
```

## Pages

| Page       | Route       | Description                    |
|------------|-------------|--------------------------------|
| Dashboard  | `/`         | System overview and metrics    |
| Chat       | `/chat`     | AI conversation interface      |
| Memory     | `/memory`   | Stored context and knowledge   |
| Settings   | `/settings` | App and model configuration    |
