# Hosted VoiceLedger on Render and Neon

The hosted service serves the React interface and FastAPI from one container. Neon stores jobs, invoices, expenses, payments and reminders across service restarts. Signed-in demo owners can enter transactions using **Type instead**, review a draft and confirm it. Choose an open invoice under **Collect** to record a later receipt against that invoice. Use fictional demo data in a dedicated database.

## Create the PostgreSQL database

1. In the [Neon Console](https://console.neon.tech), use a dedicated `voiceledger-demo` project on the **Free** plan. Select **AWS Asia Pacific (Singapore)** and **PostgreSQL 18**. Keep scale-to-zero enabled and leave Neon Auth disabled. VoiceLedger handles owner sign-in. [Neon plans](https://neon.com/docs/introduction/plans) · [Regions](https://neon.com/docs/introduction/regions)
2. Use the project's empty database, typically `neondb`, and its owner role. Select **Connect**, choose the database and role, and turn **Connection pooling** off in the connection dialog to copy the direct PostgreSQL URL. The service uses a bounded connection pool of three connections and runs Alembic migrations on startup. [Direct and pooled connections](https://neon.com/docs/connect/connection-pooling)
3. In the copied URL, change `sslmode=require` to `sslmode=verify-full` and retain `channel_binding=require` if present. Paste the URL directly into Render as the `DATABASE_URL` secret. Keep the URL in private credential storage. The container verifies the host with system CA roots. [Neon TLS configuration](https://neon.com/docs/connect/connect-securely)

## Create the web service

In the [Render Dashboard](https://dashboard.render.com/), use **New → Blueprint**. Connect the GitHub repository and select the branch containing `render.yaml`. Supply `DATABASE_URL` when prompted. Review the proposed resources before deployment. The Blueprint specifies one Free web service and generates a random `OWNER_ACCESS_TOKEN`. [Blueprint reference](https://render.com/docs/blueprint-spec)

For manual setup, choose **New → Web Service** and use these settings. [Docker services on Render](https://render.com/docs/docker)

| Setting | Value |
| --- | --- |
| Repository | `R-Sundararajan/VoiceLedger` |
| Branch | The deployment branch containing `Dockerfile.render` and `render.yaml` |
| Name | `voiceledger-demo` or a unique name for the demo |
| Language | Docker |
| Region | Singapore |
| Instance | Free |
| Root directory | Leave empty |
| Docker build context | `.` |
| Dockerfile path | `./Dockerfile.render` |
| Docker command | Leave empty to use the image command |
| Health check | `/health/ready` |
| Auto-deploy | After CI Checks Pass |

| Environment variable | Value |
| --- | --- |
| `APP_MODE` | `hosted` |
| `DATABASE_URL` | Direct Neon PostgreSQL URL, configured as a secret |
| `OWNER_ACCESS_TOKEN` | Blueprint-generated secret or a privately generated random token with at least 32 bytes of entropy |
| `PUBLIC_ORIGIN` | Leave unset for the default Render URL. Set the exact `https://` origin when using a custom domain. |
| `STT_PROVIDER`, `NLU_PROVIDER`, `TTS_PROVIDER` | `sarvam` |
| `SARVAM_API_KEY` | Leave blank or unset for manual entry. To enable cloud voice, supply a valid key privately. |
| `PORT` | Render provides it. The image uses port 10000 when it is unset. |

Render provides `RENDER_EXTERNAL_URL` for the default HTTPS origin. The process binds to `0.0.0.0` and serves traffic after database startup and migrations complete. `/health/ready` reports successful initialization and lets Neon sleep between ledger requests. Check database connectivity by signing in and opening the ledger. [Render environment](https://render.com/docs/environment-variables) · [Health checks](https://render.com/docs/health-checks)

Open the service's `onrender.com` URL. Retrieve `OWNER_ACCESS_TOKEN` privately from the service's **Environment** page and use it in the owner sign-in form. Confirm a fictional job, then select its invoice under **Collect** and confirm a receipt. Refresh **Saved jobs** to see the invoice and receipt history. The demo has one shared owner ledger. Keep its token private.

## Free plan limits

- Render Free has 512 MB RAM and one instance. After 15 minutes idle, the first request can take about a minute while it wakes. The workspace shares 750 Free instance hours per month. Its filesystem is ephemeral. [Render Free](https://render.com/docs/free) · [Render pricing](https://render.com/pricing)
- A Render Hobby workspace includes 5 GB of outbound traffic and 500 Starter build minutes per month. Keep the workspace on Hobby and the service on Free. With payment details unset, exhausting these limits pauses service or builds for the rest of the month. [Bandwidth](https://render.com/docs/outbound-bandwidth) · [Build minutes](https://render.com/docs/build-pipeline)
- Neon Free includes 1 GB of database storage and 100 compute unit-hours per project per month. The database compute sleeps after inactivity and wakes on connection. [Neon plans](https://neon.com/docs/introduction/plans)

Voice is optional in this configuration. A blank key displays the availability of recognition, interpretation and playback. The same manual workflow works throughout. For the complete local voice pipeline, use [Docker Compose](DEPLOYMENT.md).
