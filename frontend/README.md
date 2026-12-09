# KeepWarm Frontend

Next.js (App Router, TypeScript strict mode) frontend for **KeepWarm**, an uptime monitor and keep-alive service.

## Setup

1. Install dependencies:
   ```bash
   cd frontend
   npm install
   ```
2. Copy `.env.example` to `.env.local`:
   ```bash
   cp .env.example .env.local
   ```
3. Initialize the MSW service worker (required once for mock mode):
   ```bash
   npx msw init public/ --save
   ```
4. Run the development server:
   ```bash
   npm run dev
   ```
   Open [http://localhost:3000](http://localhost:3000).

## Environment Variables

| Variable | Description |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Backend base URL (e.g. `http://localhost:8000`) |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk publishable key |
| `CLERK_SECRET_KEY` | Clerk secret key |
| `NEXT_PUBLIC_USE_MOCKS` | Set to `true` to enable MSW mock mode with 10 sample monitors and 30 days of checks |

## Scripts

- `npm run dev` — Start Next.js dev server
- `npm run build` — Production build
- `npm run start` — Start production server
- `npm run lint` — Run ESLint
- `npm run typecheck` — Run `tsc --noEmit`

## Screenshot Checklist

- [ ] **Landing page (`/`)** — Hero, 3 feature cards, how-it-works, cold-start note (light & dark mode)
- [ ] **Dashboard (`/dashboard`)** — Summary cards, search bar, 10 monitors with status badges, pause/resume
- [ ] **New Monitor (`/monitors/new`)** — Platform preset selector with hints, SSRF inline validation error
- [ ] **Monitor Detail (`/monitors/1`)** — 24h/7d/30d range switcher, latency chart with slow & failed markers, checks & incidents tabs, public status toggle
- [ ] **Alert Settings (`/settings/alerts`)** — Email list with verified badges, add email form, send test email
- [ ] **API Keys (`/settings/api-keys`)** — Key prefix list, create-key one-time secret dialog, revoke confirmation
- [ ] **Public Status (`/status/studybuddy-api`)** — Public no-login page with 30-day uptime and latency chart
- [ ] **Mobile (`360px`)** — Responsive drawer navigation, stacked monitor cards, horizontally scrollable check table
