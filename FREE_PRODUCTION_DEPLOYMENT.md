# Cue free production deployment

Cue runs on one Oracle Cloud Always Free Ubuntu Ampere VM. Docker Compose starts:

- `web`: Django, the built React app, and WhatsApp browser sessions
- `worker`: continuous scans, alarms, and push delivery
- `db`: PostgreSQL
- `caddy`: automatic HTTPS

## 1. Create the VM

In Oracle Cloud, create an **Always Free eligible** `VM.Standard.A1.Flex` instance in your home region with Ubuntu 24.04. Use 2 OCPUs, 6 GB RAM, and the default boot volume. Save the SSH private key.

Add ingress rules for TCP ports 22, 80, and 443, plus UDP 443. Keep PostgreSQL and port 8000 closed to the internet.

## 2. Point a hostname at the VM

For the first deployment, convert the public IP to an sslip.io hostname. Example: `203.0.113.10` becomes `203-0-113-10.sslip.io`. A domain you own can replace this later.

## 3. Install Docker and copy Cue

SSH into the VM, install Docker Engine and the Docker Compose plugin from Docker's official Ubuntu repository, then clone the private Cue repository.

## 4. Create production secrets

Copy `.env.server.example` to `.env.production`. Set the hostname and email, then generate independent random values for `CUE_SECRET_KEY` and `POSTGRES_PASSWORD`.

## 5. Launch Cue

Run:

```bash
docker compose --env-file .env.production -f compose.production.yml up -d --build
docker compose --env-file .env.production -f compose.production.yml ps
```

Open `https://YOUR_HOSTNAME/api/health/`, then open the site and register the first account.

## 6. Verify the production flows

Connect email and WhatsApp, scan a real meeting message, approve it, enable notifications, and set a near-term alarm. Close the site and confirm that the notification and alarm still arrive.

## Updates and backups

Pull and rebuild for each release:

```bash
git pull --ff-only
docker compose --env-file .env.production -f compose.production.yml up -d --build
```

Back up PostgreSQL and the `cue_data` Docker volume before schema changes or server migration.
