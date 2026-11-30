# Recipe_IT Server Hosting Guide

This guide covers starting Recipe_IT on a computer you control, configuring Gemini, and allowing access from your local network. Public internet hosting requires additional HTTPS and network configuration; see [Public internet access](#public-internet-access).

## Before you start

- Install Python on the hosting computer. On Windows, install the Python launcher (`py`) as well.
- Put or clone the project on the hosting computer. The server must have internet access on first launch to install Python packages and must be able to reach Gemini to generate recipes.
- Keep the hosting computer running while people use the site. Closing the server window stops the app.

## Windows: start the server

Open PowerShell in the project folder (the folder containing `Backend`), then start it:

```powershell
.\Backend\Server\start_server.bat
```

On first launch, the script creates `Backend\.venv` and installs the dependencies from `Backend\requirements.txt`. Later launches check/install the declared requirements again. Keep the terminal open; the server listens on port `90` by default.

On the hosting computer, open **http://localhost:90** to check that the site loads.

## Configure Gemini and sessions

Create `Backend\.env` on the hosting computer. You can create it with Notepad:

```powershell
notepad Backend\.env
```

Add these lines, replacing the placeholders:

```dotenv
SECRET_KEY=your-long-random-secret
GEMINI_API_KEY=your-Gemini-API-key
```

- Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). Keep it on the server; never put it in frontend files or share it.
- Generate a session secret in PowerShell with `py -c "import secrets; print(secrets.token_hex(32))"`. Paste the result as `SECRET_KEY`.
- Keep `SECRET_KEY` stable. Changing it signs out users. Restart the server after editing `.env`; settings are read at startup.
- Do not commit or publish `.env`. The repository's `.gitignore` is intended to keep it private.

The site can start without a Gemini key, but recipe generation will be unavailable. If generation reports “Recipe generation is not available right now,” confirm that `Backend\.env` is on the hosting computer, that `GEMINI_API_KEY` is non-empty and valid, and restart the server. Check the server console for a Gemini key rejection message; never print or send the key itself.

## Allow local-network access

1. On the hosting computer, run `ipconfig` and note the IPv4 address under its active Wi-Fi or Ethernet adapter.
2. On another device on the same local network, open `http://<hosting-computer-ip>:90`, replacing the placeholder with that address. For example: `http://192.168.1.50:90`. Use `http://`, not `https://`, unless HTTPS has been configured.
3. If the page does not load, run PowerShell as Administrator on the Windows hosting computer and allow TCP port 90 from the local subnet:

   ```powershell
   New-NetFirewallRule -DisplayName "Recipe_IT TCP 90 (LAN)" -Direction Inbound -Protocol TCP -LocalPort 90 -Action Allow -Profile Any -RemoteAddress LocalSubnet
   ```

4. Make sure both devices are on the same non-guest network. Guest Wi-Fi and router client isolation can block devices from communicating.

The app binds to `0.0.0.0` by default, so it listens on the host's network interfaces. `PORT` can override the default port, for example in PowerShell:

```powershell
$env:PORT = "8080"
.\Backend\Server\start_server.bat
```

## Linux

The `.bat` launcher is Windows-only. From the project folder, create the environment, install dependencies, and start the Python server:

```bash
python3 -m venv Backend/.venv
Backend/.venv/bin/python -m pip install -r Backend/requirements.txt
HOST=0.0.0.0 PORT=8080 Backend/.venv/bin/python Backend/Server/start_server.py
```

Port `90` is below `1024` and normally requires elevated privileges on Linux. Avoid running the app as root just to bind that port; use an unprivileged app port such as `8080` behind a reverse proxy instead.

Create `Backend/.env` with the same `SECRET_KEY` and `GEMINI_API_KEY` settings described above. Keep the process running with your host's service manager for a persistent deployment.

## Public internet access

Being reachable on a local network does not automatically make the app available over the public internet. A public deployment needs:

- A public host or router that accepts inbound connections. For a home server, configure the router to forward traffic to the hosting computer's stable/reserved LAN address.
- An inbound firewall rule at the operating system and hosting provider.
- A domain name or public IP address.
- HTTPS. Do not expose the app publicly over plain HTTP: login sessions and account traffic need encryption. Use a properly configured HTTPS reverse proxy or a hosting platform that provides HTTPS, then set `SESSION_COOKIE_SECURE=1` in `Backend\.env`.

Some internet providers block inbound connections or use carrier-grade NAT, which prevents router port forwarding. In that case, use a public hosting provider or a secure tunneling service rather than opening random ports.

## Database and backups

By default, the SQLite database is `Backend\recipe_it.db` on Windows (`Backend/recipe_it.db` on Linux). If `DATABASE_PATH` is set in the environment or `.env`, the app uses that configured path instead.

Stop the server before making a backup. Copy the database file to a separate, access-controlled location and protect it like user data. Deleting the database permanently removes accounts, pantry items, and saved recipes; the app creates a new empty database on the next start.

## Troubleshooting

| Symptom | Check |
|---|---|
| Launcher says Python is missing | Install Python and the Windows `py` launcher, then run the `.bat` file again. |
| Package installation fails | Check that the host has internet access and that `Backend\requirements.txt` is present. |
| `PORT` is already in use | Stop the other process using the port or start with a different `PORT`. |
| Site works on the host but not another LAN device | Use the host's current Wi-Fi/Ethernet IPv4, allow inbound TCP 90, and check guest Wi-Fi/client isolation. |
| Site works on the LAN but not outside it | Configure public routing/port forwarding and provider firewall rules; confirm the ISP allows inbound traffic. |
| Site loads but recipe generation is unavailable | Check that `Backend\.env` exists on the host, verify the Gemini key is valid and permitted for the Gemini API, then restart the app. Do not share the key. |
