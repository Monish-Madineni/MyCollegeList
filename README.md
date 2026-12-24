# MyCollegeList

Run the app locally with Python:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8765
```

## Google sign-in

1. In the [Google Auth Platform](https://console.cloud.google.com/auth/clients), configure the consent screen and create a **Web application** OAuth client. If the app is in testing, add the Google accounts that will test it.
2. Add `http://127.0.0.1:8765/auth/google/callback` to the client's authorized redirect URIs.
3. Set these environment variables in the terminal that launches Uvicorn:

```powershell
$env:GOOGLE_CLIENT_ID = '<your OAuth client ID>'
$env:GOOGLE_CLIENT_SECRET = '<your OAuth client secret>'
$env:GOOGLE_REDIRECT_URI = 'http://127.0.0.1:8765/auth/google/callback'
```

Restart the server and open a college's **Discussions** tab. The first Google sign-in creates a MyCollegeList account. The app uses the Google profile name and account identifier, and does not request email access. Keep the OAuth secret out of Git.

## Deploy on Render

1. Create a separate **Web application** OAuth client for the live website in [Google Auth Platform](https://console.cloud.google.com/auth/clients). Add this exact authorized redirect URI. If you keep the app in **Testing**, use a Google account listed under **Audience → Test users**. For a public launch, review the consent screen, authorized domain, and publishing status.

   ```text
   https://www.mycollegelist.xyz/auth/google/callback
   ```

2. Copy the PostgreSQL connection string from **Connect** in the Neon Console. The app uses this database for accounts, discussions, votes, and sessions. Local development uses SQLite when `DATABASE_URL` is unset.
3. In the service's **Environment** tab, set the following values. Store the client secret in Render rather than in Git.

   | Key | Value |
   | --- | --- |
   | `GOOGLE_CLIENT_ID` | Production OAuth client ID |
   | `GOOGLE_CLIENT_SECRET` | Production OAuth client secret |
   | `GOOGLE_REDIRECT_URI` | `https://www.mycollegelist.xyz/auth/google/callback` |
   | `DATABASE_URL` | Neon PostgreSQL connection string, including its SSL options |

4. Deploy the Git commit containing the discussion and account changes. The build must install `requirements.txt`. Keep the existing start command if it already runs the FastAPI app on Render's assigned port. The standard commands are below. [Render FastAPI setup](https://render.com/docs/deploy-fastapi)

   ```bash
   pip install -r requirements.txt
   uvicorn main:app --host 0.0.0.0 --port "$PORT"
   ```

5. On the [live website](https://www.mycollegelist.xyz/), open a college's **Discussions** tab and sign in with Google. Post a test question and confirm it is still present after a redeploy.
