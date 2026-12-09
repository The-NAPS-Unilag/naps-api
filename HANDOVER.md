# NAPS handover guide

This guide is for whoever looks after NAPS next. It assumes you can follow steps and copy commands into a terminal, but not that you're a developer. If a word is new to you, the step around it should still make sense.

The same guide sits in all three code repositories, so it doesn't matter which one you open first.

## What NAPS is made of

NAPS has three parts. Each one lives in its own GitHub repository under the [The-NAPS-Unilag](https://github.com/The-NAPS-Unilag) organisation.

| Part | What it does | Repository | Built with |
|---|---|---|---|
| API (the backend) | Stores all the data, logs people in, sends emails, saves uploads. The other two parts talk to it. | [naps-api](https://github.com/The-NAPS-Unilag/naps-api) | Python (Flask) |
| Student app | The website students use: forums, events, resources, mentorship, profile. | [naps-web](https://github.com/The-NAPS-Unilag/naps-web) | React (Vite) |
| Admin dashboard | The website admins use to manage users, approve resources, run events and see reports. | [admin-dashboard](https://github.com/The-NAPS-Unilag/admin-dashboard) | React (Vite) |

They depend on four outside services:

| Service | What NAPS uses it for |
|---|---|
| A PostgreSQL database (currently [Neon](https://neon.tech)) | Every user, post, event and resource. |
| An email account (currently Gmail) | Sign-up codes and password-reset codes. |
| [Cloudinary](https://cloudinary.com) | Stores uploaded files: profile pictures, resource documents. |
| Hosting | Somewhere to run the API and serve the two websites. |

Here's how they connect:

```
 Students' browsers ──► Student app (Vercel) ──┐
                                               ├──► API ──► Database (Neon)
 Admins' browsers ────► Admin dashboard ───────┘     │
                                                     ├──► Email (Gmail)
                                                     └──► Files (Cloudinary)
```

The two websites are just files served to the browser. All the real work and all the secrets live in the API.

## Accounts to hand over

Make sure the new maintainer gets access to every one of these. Losing access to any of them can take NAPS down.

| Account | Why it matters | How to hand it over |
|---|---|---|
| GitHub organisation The-NAPS-Unilag | Holds all the code. | Add them as an owner of the organisation. |
| Vercel (or wherever the websites are hosted) | Runs the student app and admin dashboard. | Invite them to the team, or transfer the projects. |
| The API host | Runs the API. | Invite them to the team or project. |
| Neon | Holds the database, the most important thing. | Invite them to the organisation or transfer the project. |
| Cloudinary | Holds every uploaded file. | Add them as a user with admin rights. |
| The Gmail account that sends emails | Without it, nobody can sign up or reset a password. | Hand over the login, and move 2-step verification to their phone. |
| Domain registrar (if you use a custom domain) | Controls the website address. | Add them, or transfer the domain. |

Once they have access, change the passwords and secrets (see [Handover checklist](#handover-checklist)).

### Where things live today

Fill in the blanks before you hand this over.

| Thing | Address |
|---|---|
| Student app | https://naps-web-ten.vercel.app |
| Admin dashboard | https://admin-dashboard-mu-inky-66.vercel.app |
| API | Vercel, team `naps-teams-projects`, project `naps-api`. Redeploys on every push to `main`. Public address: ______________________ (the websites call it with `/api` on the end) |
| Database | Neon project, database `naps-db`, region Frankfurt (eu-central-1) |
| Email account | ______________________ |
| Cloudinary cloud name | ______________________ |

## Part 1: run NAPS on your own computer

You don't need this to keep the live site running. You do need it to make changes safely: try them on your computer first.

### Install these tools once

| Tool | Version | Where to get it |
|---|---|---|
| Git | any recent | https://git-scm.com/downloads |
| Node.js | 22 (anything from 20.19 works) | https://nodejs.org (pick the "LTS" download) |
| Python | 3.11 (3.10 to 3.12 work) | https://www.python.org/downloads |
| Docker Desktop | any recent (optional, but makes the database easy) | https://www.docker.com/products/docker-desktop |
| A code editor | | [VS Code](https://code.visualstudio.com) is free and fine |

To check they installed, open a terminal (Terminal on Mac, PowerShell on Windows) and run:

```bash
git --version
node --version
python3 --version   # on Windows: python --version
docker --version
```

Each should print a version number.

### Get the code

Put all three repositories side by side in one folder:

```bash
mkdir naps && cd naps
git clone https://github.com/The-NAPS-Unilag/naps-api.git
git clone https://github.com/The-NAPS-Unilag/naps-web.git
git clone https://github.com/The-NAPS-Unilag/admin-dashboard.git
```

### Step 1: start a database

The easiest way is Docker. This starts a PostgreSQL database on your computer and keeps its data between restarts:

```bash
docker run -d --name naps-db --restart unless-stopped \
  -e POSTGRES_USER=naps -e POSTGRES_PASSWORD=naps -e POSTGRES_DB=naps_dev \
  -p 5432:5432 -v naps-db-data:/var/lib/postgresql/data postgres:16-alpine
```

Also make a second, empty database for the automated tests. They wipe it every time they run, so it must never be the real one:

```bash
docker exec naps-db createdb -U naps naps_test
```

No Docker? Two other options:
- Install [Postgres.app](https://postgresapp.com) (Mac) or the [PostgreSQL installer](https://www.postgresql.org/download/) (Windows), then create databases called `naps_dev` and `naps_test`.
- Create a free Neon project just for development and use its connection string. Never point your computer at the live database while you're experimenting.

### Step 2: run the API

```bash
cd naps-api
python3 -m venv .venv                 # Windows: python -m venv .venv
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                  # Windows: copy .env.example .env
```

The `venv` lines create a private space for the API's Python packages. Run the `activate` line again each time you open a new terminal to work on the API.

Now open `.env` in your editor and set at least these:

```
DATABASE_URI=postgresql://naps:naps@localhost:5432/naps_dev
TEST_DATABASE_URI=postgresql://naps:naps@localhost:5432/naps_test
SECRET_KEY=any-long-random-text
JWT_SECRET_KEY=any-other-long-random-text
```

The email and Cloudinary lines can stay as they are for now. Sign-up emails and file uploads won't work until you fill them in (see [Getting the email password](#getting-the-email-password) and [Getting the Cloudinary keys](#getting-the-cloudinary-keys)).

Create the tables, then an admin account and an API key for the admin dashboard:

```bash
flask --app run db upgrade
flask --app run create-admin
flask --app run create-api-key
```

`create-admin` asks for an email, a name and a password (at least 8 characters, with a capital letter, a number and a symbol such as `!` or `@`). `create-api-key` prints a long code. Copy it; you need it in step 4.

Start the API:

```bash
python run.py
```

Open http://127.0.0.1:5001/health in a browser. You should see `"status": "healthy"`. Leave this terminal running.

The API uses port 5001 on your computer because Macs use port 5000 for AirPlay. To change it, add `PORT=5000` to `.env`.

### Step 3: run the student app

Open a new terminal:

```bash
cd naps-web
npm install
cp .env.example .env
```

In `.env`, set:

```
VITE_APP_NAPS_URL=http://127.0.0.1:5001/api
```

Then:

```bash
npm run dev
```

It prints an address like http://localhost:5173. Open it and sign up as a student. The sign-up code arrives by email, so email has to be set up in the API's `.env` first.

### Step 4: run the admin dashboard

Open another terminal:

```bash
cd admin-dashboard
npm install
cp .env.example .env
```

In `.env`, set:

```
VITE_API_URL=http://127.0.0.1:5001/api
VITE_API_KEY=the-code-from-create-api-key
```

Then:

```bash
npm run dev
```

Open the address it prints (if the student app already uses 5173, this one picks 5174) and log in with the admin you created.

Any time you change a `.env` file in the student app or admin dashboard, stop the server (Ctrl+C) and start it again.

## Part 2: settings (environment variables)

Settings and secrets don't live in the code. Each app reads them from environment variables: a `.env` file on your computer, or a settings page on the hosting service. Each repository has a `.env.example` file listing every setting with a short note.

Never put real secrets in GitHub. The `.env` files are already set to be ignored by Git.

### API settings

| Name | Needed? | What it is | Example |
|---|---|---|---|
| `DATABASE_URI` | Yes | The database connection string. Neon gives you this. | `postgresql://user:pass@host/naps-db?sslmode=require` |
| `SECRET_KEY` | Yes | Random text used to sign things. Keep it secret. | see below |
| `JWT_SECRET_KEY` | Yes | Random text used to sign login tokens. Changing it logs everyone out. | see below |
| `EMAIL_USER` | Yes | The email address that sends sign-up and reset codes. | `naps.unilag@gmail.com` |
| `EMAIL_PASSWORD` | Yes | That account's app password (not its normal password). | 16 letters |
| `CLOUDINARY_CLOUD_NAME` | Yes | From the Cloudinary dashboard. | `naps-cloud` |
| `CLOUDINARY_API_KEY` | Yes | From the Cloudinary dashboard. | numbers |
| `CLOUDINARY_API_SECRET` | Yes | From the Cloudinary dashboard. | letters and numbers |
| `APP_ENV` | On servers | `production` on the live server, `development` on your computer. Docker sets `production` for you. | `production` |
| `CORS_ORIGINS` | If you change website addresses | Extra website addresses allowed to talk to the API, separated by commas. The two current Vercel addresses and anything on `localhost` are always allowed. | `https://naps.org.ng,https://admin.naps.org.ng` |
| `RUN_MIGRATIONS` | Recommended on servers | Set to `1` and the API updates the database structure every time it starts. | `1` |
| `APP_TIMEZONE` | No | Time zone that event times are entered in. Defaults to Lagos. | `Africa/Lagos` |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_SSL`, `MAIL_USE_TLS` | No | Only if you stop using Gmail. | `smtp-relay.brevo.com`, `587`, `False`, `True` |
| `PORT` | No | The port to listen on. Most hosts set this for you. | `5000` |
| `PROD_DATABASE_URI`, `PROD_SECRET_KEY` | No | Older names. If set, they win over `DATABASE_URI` and `SECRET_KEY` when `APP_ENV=production`. Easiest to leave them unset. | |
| `TEST_DATABASE_URI`, `TEST_SECRET_KEY` | Only for tests | The throwaway test database. Must be on your own computer. | `postgresql://naps:naps@localhost:5432/naps_test` |

#### Making random secrets

Run this and copy the output. Run it again for a second value:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

#### Getting the email password

Gmail won't accept the normal account password from an app. You need an "app password":

1. Sign in to the Gmail account at https://myaccount.google.com.
2. Turn on 2-Step Verification under **Security** if it isn't on already.
3. Search the account settings for **App passwords** and create one called "NAPS".
4. Google shows 16 letters. That's `EMAIL_PASSWORD`. The Gmail address is `EMAIL_USER`.

Gmail limits how many emails one account can send in a day (around 500 for a normal account). That's plenty for sign-ups at one department. If NAPS grows past it, switch to an email service such as Brevo, Mailgun or Resend: they give you SMTP details to put in `MAIL_SERVER`, `MAIL_PORT`, `EMAIL_USER` and `EMAIL_PASSWORD`.

#### Getting the Cloudinary keys

Sign in at https://cloudinary.com, open the dashboard (or **Settings > API Keys**), and copy the cloud name, API key and API secret.

### Student app settings

| Name | Needed? | What it is | Example |
|---|---|---|---|
| `VITE_APP_NAPS_URL` | Yes | The API's address, ending in `/api`. | `https://naps-api.onrender.com/api` |
| `VITE_APP_SOCKET_URL` | No | The address for live forum updates. Leave it out and the app uses the API address without `/api`. | `https://naps-api.onrender.com` |

### Admin dashboard settings

| Name | Needed? | What it is | Example |
|---|---|---|---|
| `VITE_API_URL` | Yes | The API's address, ending in `/api`. | `https://naps-api.onrender.com/api` |
| `VITE_API_KEY` | Yes | A key made with `flask --app run create-api-key`. | a long code |

Two things to know about website settings (the ones starting with `VITE_`):
- They're baked in when the site is built. After changing one on Vercel, Cloudflare or Netlify, you must redeploy the site for it to take effect.
- Anyone can see them in their browser. That's fine for the API address. The admin API key is visible too, which is why admin actions also need an admin login.

## Part 3: putting NAPS online

### What we recommend

| Part | Recommended | Why | Also works |
|---|---|---|---|
| Database | Neon (already in use) | Free tier, managed backups, nothing to maintain. | Supabase, Render Postgres, Railway Postgres, any PostgreSQL 14+ |
| API | Render, using the Dockerfile | Simple, deploys from GitHub on every push, supports live forum updates. | Railway, Fly.io, any Linux server with Docker |
| Student app | Vercel (already in use) | Free, deploys from GitHub on every push. | Cloudflare Pages, Netlify |
| Admin dashboard | Vercel (already in use) | Same. | Cloudflare Pages, Netlify |

One rule for the API: **don't host it on Vercel or another "serverless" platform.** (It's on Vercel today. Everything works there except live forum updates, so moving it to Render is the first improvement worth making.) The repository has a `vercel.json` from earlier, and the API will start there, but live forum updates (new replies appearing without refreshing) need a server that stays running. Serverless platforms shut down between requests.

Also keep the API at **one** running copy (one instance or machine). Live forum updates only reach people connected to the same copy. Running two needs extra setup (Redis) that NAPS doesn't have yet. One copy handles a department-sized crowd comfortably.

The order is: database, then API, then the two websites, then connect them.

### Database on Neon

NAPS already has one. For a new one:

1. Sign in at https://neon.tech and create a project. Pick the region closest to most users (Frankfurt is the closest to Nigeria that Neon currently offers).
2. Open **Connection Details** and copy the connection string. It looks like `postgresql://user:password@ep-something.neon.tech/neondb?sslmode=require`.
3. That's `DATABASE_URI` for the API.

The API creates its own tables the first time it starts with `RUN_MIGRATIONS=1`, or when you run `flask --app run db upgrade`.

### API on Render (recommended)

1. Sign in at https://render.com with GitHub.
2. Click **New > Web Service** and choose the `naps-api` repository.
3. Render notices the `Dockerfile` and picks **Docker** as the runtime. Keep it.
4. Pick an instance type. The free one works, but it goes to sleep after about 15 minutes with no visitors, and the next visitor waits up to a minute for it to wake. For a site students rely on, pay for the smallest always-on plan. Check Render's pricing page for the current cost.
5. Under **Environment**, add every "Yes" setting from [API settings](#api-settings), plus `RUN_MIGRATIONS=1`.
6. Under **Advanced**, set **Health Check Path** to `/health`.
7. Click **Create Web Service**. The first build takes a few minutes.
8. Render gives you an address like `https://naps-api.onrender.com`. Open `https://naps-api.onrender.com/health` and check it says `healthy`.

From now on, every push to the `main` branch of `naps-api` redeploys the API automatically.

### API on Railway (alternative)

1. Sign in at https://railway.com with GitHub. Click **New Project > Deploy from GitHub repo** and choose `naps-api`.
2. Railway builds the `Dockerfile` by itself.
3. Open the service's **Variables** tab and add the same settings as for Render.
4. Under **Settings > Networking**, click **Generate Domain**.
5. Under **Settings > Deploy**, keep it at one replica, and set the health check path to `/health`.

### API on Fly.io (alternative)

Needs the `fly` command line tool from https://fly.io/docs/flyctl/install/.

```bash
cd naps-api
fly launch --no-deploy        # say yes to using the Dockerfile; pick a region
fly secrets set DATABASE_URI="..." SECRET_KEY="..." JWT_SECRET_KEY="..." \
  EMAIL_USER="..." EMAIL_PASSWORD="..." CLOUDINARY_CLOUD_NAME="..." \
  CLOUDINARY_API_KEY="..." CLOUDINARY_API_SECRET="..." RUN_MIGRATIONS=1
fly deploy
fly scale count 1
```

In the generated `fly.toml`, set `internal_port = 5000`. To stop the API from sleeping, set `auto_stop_machines = "off"`.

### API on your own server (alternative)

Any Linux server with Docker installed (DigitalOcean, Hetzner, AWS Lightsail and so on):

```bash
git clone https://github.com/The-NAPS-Unilag/naps-api.git && cd naps-api
nano .env      # paste the API settings, one per line, plus RUN_MIGRATIONS=1
docker build -t naps-api .
docker run -d --name naps-api --restart unless-stopped --env-file .env -p 5000:5000 naps-api
```

To update later: `git pull`, run the `docker build` line again, then `docker rm -f naps-api` and the `docker run` line again.

You also need HTTPS in front of it, because browsers block websites on `https://` from calling an API on plain `http://`. The simplest way is [Caddy](https://caddyserver.com), which gets a certificate by itself. Its whole config can be one line: `api.yourdomain.com { reverse_proxy localhost:5000 }`. Cloudflare in front of the server also works; leave WebSockets turned on in its Network settings.

### Student app on Vercel

1. Sign in at https://vercel.com with GitHub. Click **Add New > Project** and import `naps-web`.
2. Vercel detects Vite. Keep the defaults (build command `npm run build`, output folder `dist`).
3. Under **Environment Variables**, add `VITE_APP_NAPS_URL` with your API address plus `/api`.
4. Click **Deploy**.

The `vercel.json` in the repository already handles page refreshes on inner pages and caching.

### Student app on Cloudflare Pages (alternative)

1. In the Cloudflare dashboard, go to **Workers & Pages > Create > Pages > Connect to Git** and pick `naps-web`.
2. Framework preset: **React (Vite)**. Build command `npm run build`, output directory `dist`.
3. Add environment variables: `VITE_APP_NAPS_URL`, and `NODE_VERSION` set to `22`.
4. Click **Save and Deploy**.

Cloudflare Pages sends unknown addresses to the app automatically, so refreshing an inner page works.

### Student app on Netlify (alternative)

Import the repository, set the build command to `npm run build`, the publish directory to `dist`, and add `VITE_APP_NAPS_URL` and `NODE_VERSION=22`. The `public/_redirects` file handles inner-page refreshes.

### Admin dashboard

Exactly the same as the student app, using the `admin-dashboard` repository. The settings are `VITE_API_URL` (API address plus `/api`) and `VITE_API_KEY`.

To get the API key for the live site, run `create-api-key` against the live database. On Render, open the service, click **Shell**, and run:

```bash
flask --app run create-api-key
```

Render's shell is only on paid plans. On the free plan, run the command on your own computer instead, with `DATABASE_URI` in your `.env` temporarily set to the live database. Put it back afterwards.

On Railway, run the same command through `railway run`. On Fly.io, use `fly ssh console`. On your own server, use `docker exec -it naps-api flask --app run create-api-key`.

### Connect everything

1. Both websites need the API address, ending in `/api`. Set it, then redeploy them.
2. The API only accepts requests from websites it knows. The two current Vercel addresses and `localhost` are built in. For any other address (a new Vercel project, Cloudflare, a custom domain), add it to `CORS_ORIGINS` on the API, comma separated, with `https://` and no slash at the end. Then restart the API.
3. Check: open the student app, log in, open a forum thread in two browser windows, and post a reply in one. It should appear in the other without refreshing.

If the websites show "Network Error" or nothing loads, it's almost always step 2. See [When something goes wrong](#when-something-goes-wrong).

### Using your own domain

Say you own `naps.org.ng`:

1. Website: in Vercel, open the project's **Settings > Domains** and add `naps.org.ng` (and `admin.naps.org.ng` on the admin project). Vercel shows DNS records to add at your domain registrar.
2. API: add `api.naps.org.ng` as a custom domain on Render (Settings > Custom Domains) and add the DNS record it shows.
3. Update the settings: `VITE_APP_NAPS_URL=https://api.naps.org.ng/api` and `VITE_API_URL=https://api.naps.org.ng/api` on the websites (then redeploy), and `CORS_ORIGINS=https://naps.org.ng,https://admin.naps.org.ng` on the API.

## Part 4: everyday jobs

### Add another admin

On your computer pointed at the live database, or in the API host's shell:

```bash
flask --app run create-admin                  # a super admin (can add other admins)
flask --app run create-admin --no-super       # a normal admin
```

To turn an existing student account into an admin (this also sets a new password):

```bash
flask --app run create-admin --email them@example.com --promote --no-super
```

### Update the database structure

When a developer changes what the database stores, they add a "migration" file under `naps-api/migrations/versions/`. The live database has to catch up. With `RUN_MIGRATIONS=1` on the API host, that happens on every deploy. To do it by hand:

```bash
flask --app run db current    # which version the database is on
flask --app run db upgrade    # bring it up to date
```

Run these with `DATABASE_URI` pointing at the database you mean to change, and back up first (next section).

### Back up the database

Neon keeps a restore history, so you can roll the whole database back to an earlier moment from the **Restore** page in the Neon console. How far back you can go depends on your plan.

For your own copy, which is worth making before any big change:

```bash
pg_dump "your-DATABASE_URI" --format=custom --file=naps-backup-2026-12-09.dump
```

`pg_dump` comes with PostgreSQL (or use Docker: `docker run --rm -v "$PWD":/out postgres:16-alpine pg_dump "your-DATABASE_URI" -Fc -f /out/naps.dump`). Keep backups somewhere private: they contain everyone's details.

### See what went wrong

- API problems: open the logs on the API host (Render: the **Logs** tab). Errors show there with the time they happened.
- Website problems: in the browser, right-click, choose **Inspect**, then open the **Console** and **Network** tabs. Red lines show what failed.
- Admin actions: the admin dashboard has an **Audit Logs** page.

### Run the automated tests

The tests check that the main features still work. Run them before you deploy a change.

```bash
cd naps-api && python -m pytest        # needs TEST_DATABASE_URI set to a local database
cd naps-web && npm test -- --run
cd naps-web && npm run lint
cd admin-dashboard && npm run lint && npm run build
```

GitHub also runs the API tests automatically on every push to `naps-api` (see the **Actions** tab on GitHub). A red cross there means something broke.

## When something goes wrong

| What you see | Likely cause | Fix |
|---|---|---|
| Websites say "Network Error", nothing loads | The API is down, or it doesn't accept the website's address. | Open `<api address>/health`. If it loads, add the website address to `CORS_ORIGINS` and restart the API. |
| Admin dashboard says "Cannot reach the API. Check the VITE_API_URL setting." | The setting is missing or wrong on the host. | Set `VITE_API_URL` to the API address plus `/api`, then redeploy. |
| Admin login says "API key is missing" or that the key is invalid | `VITE_API_KEY` is missing, or that key was deleted. | Make a new key with `create-api-key`, set it, redeploy. |
| Sign-up or reset code never arrives | Wrong `EMAIL_USER`/`EMAIL_PASSWORD`, Gmail blocked it, or it's in spam. | Check the API logs for an email error. Make a fresh app password. |
| "Too many requests" when asking for a code | A safety limit: 3 codes per email every 15 minutes, at least 1 minute apart. Codes expire after 5 minutes. | Wait 15 minutes and try again. |
| Refreshing a page gives a 404 | The host isn't sending inner pages to the app. | Vercel and Netlify are already set up. On another host, send all unknown addresses to `index.html`. |
| The site is slow on the first visit of the day | The API host's free plan put it to sleep. | Move to an always-on plan. |
| Forum replies only appear after refreshing | The API is on a serverless host, or more than one copy is running. | Host it on Render, Railway, Fly.io or a server, with one copy. |
| File uploads fail | Wrong Cloudinary keys, or the file is over 4.5 MB. | Check the Cloudinary settings and logs. |
| Everyone got logged out | `JWT_SECRET_KEY` changed, or 7 days passed (logins last 7 days). | Normal. Log in again. |
| Students see an old version of the site | The student app can be installed like a phone app, and it caches itself. | It updates on the next visit. If it doesn't, close every NAPS tab and open it again. |
| Event shows as past/upcoming at the wrong time | Event times are treated as Lagos time. | Check `APP_TIMEZONE`. |
| API won't start: "relation does not exist" | The database is missing tables. | Run `flask --app run db upgrade`, or set `RUN_MIGRATIONS=1`. |

## Handover checklist

Old maintainer:

- [ ] Fill in the blanks in [Where things live today](#where-things-live-today).
- [ ] Give the new maintainer owner access to GitHub, the hosts, Neon, Cloudinary and the email account.
- [ ] Make sure the new maintainer has an admin account on the admin dashboard.
- [ ] Hand over the domain, if there is one.
- [ ] Remove your own access once they confirm everything works.

New maintainer, once you have access:

- [ ] Change the database password in Neon (it gives you a new connection string), then update `DATABASE_URI` on the API host.
- [ ] Make a new Gmail app password and delete the old one. Update `EMAIL_PASSWORD`.
- [ ] Make a new Cloudinary API secret and update `CLOUDINARY_API_SECRET`.
- [ ] Make new `SECRET_KEY` and `JWT_SECRET_KEY` values. This logs everyone out once.
- [ ] Make a new API key with `create-api-key`, put it in the admin dashboard's `VITE_API_KEY`, redeploy, and delete old keys from the database (`api_key` table) if you want to be thorough.
- [ ] Check `<api address>/health`, log in to both websites, and send yourself a password reset.
- [ ] Take a database backup and store it somewhere private.

## Things to know before changing anything

- **Never run the tests against the live database.** They delete everything. They refuse to run against anything that isn't on your own computer, unless someone overrides that on purpose.
- **Try changes on your computer first**, then push to GitHub. Pushing to the main branch deploys straight to the live site.
- **Each repository has its own lock file** (`package-lock.json`). Use `npm`, not `bun` or `yarn`, so everyone installs the same versions.
- **The API's `README.md`** is the full list of API endpoints, for developers. `docs/API_ROUTES.md` is a shorter version.
- **Live forum updates need one always-on API.** See [What we recommend](#what-we-recommend).
- **Deleting a student who has posted** doesn't wipe their posts. Their account is anonymised and switched off instead, so forum threads stay readable.

### Known gaps

These work today but are worth fixing when someone has time:

- Any logged-in student can call the list-all-users endpoint (`GET /api/users`). No screen uses it. Limiting it to admins is a small change.
- The live-forum connection trusts the user ID the browser sends. Checking it against the login would be safer.
- A student can RSVP to the same event twice. The database doesn't prevent duplicates yet.
- Live updates can't run on more than one copy of the API without adding Redis.
