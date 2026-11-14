# REMOTE_ACCESS_FIX.md — HARMOS server remote access repair

Status: BLOCKED — SSH over WireGuard is firewalled on the server.
Date: 2026-11-13
Owner: Wali (founder). Executor: anyone with local access to the Pop!_OS server.
Scope: restore SSH + VS Code + WebUI access from the Windows laptop over the existing WireGuard tunnel. No product code, no repo changes.

---

## 0. Current state (measured, not assumed)

### Server — pop-os
| Item | Value |
|---|---|
| OS | Pop!_OS 24.04 LTS, kernel 7.1.5-76070105-generic |
| LAN | 192.168.18.114/24 via 192.168.18.1, interface wlp10s0 (Wi-Fi) |
| Public IPv6 | 2407:aa80:116:1b6a::4/128 (DHCPv6) and 2407:aa80:116:1b6a:ef0a:226:a6d5:3c42/64 (stable) |
| WireGuard | wg0 = 10.77.0.1/24, ListenPort 51820, dual-stack bind confirmed |
| WG peer | laptop public key, AllowedIPs 10.77.0.2/32 |
| wg-quick@wg0 | enabled (survives reboot) |
| sshd | active, listening 0.0.0.0:22 and [::]:22 |
| Sleep | sleep/suspend/hibernate/hybrid-sleep targets masked |
| WebUI | Open WebUI on port 8100 (Docker) |
| Ollama | 11434 / relay 11435 — MUST NOT be exposed |
| Syncthing | listening 22000 |

### Laptop — HARMOS (Windows)
| Item | Value |
|---|---|
| Wi-Fi IPv4 | 192.168.18.30/24, gateway 192.168.18.1 (different house, same CPE default subnet) |
| Wi-Fi IPv6 | 2407:aa80:116:1cc6::1 — obtained after enabling ms_tcpip6 on Wi-Fi |
| WireGuard | installed on Windows, tunnel active, 10.77.0.2 |
| WSL2 | hostname HARMOS, user ahmad, NO global IPv6 (Hyper-V NAT) |
| Ping to 10.77.0.1 | WORKS, 37–73 ms |
| SSH to 10.77.0.1 | FAILS — connection timed out (WinError 10060) |

### Server UFW at time of failure (numbered)
```
[ 1] 8100/tcp on lo             ALLOW IN    Anywhere
[ 2] 8100/tcp on docker0        ALLOW IN    Anywhere
[ 3] 8100/tcp                   DENY IN     Anywhere
[ 4] 22/tcp                     ALLOW IN    192.168.18.0/24
[ 5] 22                         DENY IN     Anywhere
[ 6] 51820/udp on wlp10s0       ALLOW IN    Anywhere
[ 7] 22/tcp on wg0              ALLOW IN    Anywhere
[ 8] 8100/tcp (v6) on lo        ALLOW IN    Anywhere (v6)
[ 9] 8100/tcp (v6) on docker0   ALLOW IN    Anywhere (v6)
[10] 8100/tcp (v6)              DENY IN     Anywhere (v6)
[11] 22 (v6)                    DENY IN     Anywhere (v6)
[12] 51820/udp (v6) on wlp10s0  ALLOW IN    Anywhere (v6)
[13] 22/tcp (v6) on wg0         ALLOW IN    Anywhere (v6)
```

---

## 1. Root cause

UFW evaluates user rules in numbered order and stops at the first match.

Rule [5] `22 DENY IN Anywhere` is reached BEFORE rule [7] `22/tcp on wg0 ALLOW IN`.
Therefore every TCP/22 packet arriving on wg0 is dropped by rule [5]. Rule [7] is never evaluated.

- ICMP echo passes because UFW permits it in its default before-rules. That is why ping works.
- The action is DROP, not REJECT. That is why the client sees a timeout (10060) rather than "connection refused".

Conclusion: WireGuard, IPv6, routing, sshd, and the laptop are all healthy. The only defect is firewall rule ordering on the server.

Secondary issue: port 8100 (Open WebUI) is denied everywhere except lo and docker0, so even after SSH is fixed the RAG chat will not be reachable over the tunnel until 8100 is allowed on wg0.

---

## 2. The fix — SERVER SIDE (requires local or out-of-band access)

There is no remote trick that changes a firewall you cannot log into. Every TCP port on the server is currently firewalled from the tunnel, and IPv6 SSH is denied by rule [11].

### 2.1 Send this exact block to whoever is physically at the server

```bash
sudo ufw insert 1 allow in on wg0 to any port 22 proto tcp
sudo ufw insert 2 allow in on wg0 to any port 8100 proto tcp
sudo ufw reload
sudo ufw status numbered
```

Line 1 restores SSH over the tunnel.
Line 2 makes Open WebUI reachable over the tunnel.
Lines 3–4 apply and prove the new ordering.

### 2.2 Expected result

The two new rules must appear ABOVE the `22 DENY IN Anywhere` rule:

```
[ 1] 22/tcp on wg0              ALLOW IN    Anywhere
[ 2] 8100/tcp on wg0            ALLOW IN    Anywhere
[ 3] 8100/tcp on lo             ALLOW IN    Anywhere
...
[ 7] 22                         DENY IN     Anywhere
```

The old wg0 allow rules further down become redundant but harmless. Leave them for now; remove later only if you re-verify the full list.

### 2.3 Confirm on the server

```bash
sudo wg show
sudo ss -tlnp | grep ':22'
systemctl is-active ssh
sudo ufw status numbered
```

Expect: wg0 up with a peer, sshd listening on 0.0.0.0:22 and [::]:22, ssh active, and the two wg0 allows numbered before the deny.

Ask the helper to paste back the full `sudo ufw status numbered` output.

---

## 3. If nobody is at the server

Options, in order of preference:

1. A trusted person at the server house runs the four lines in section 2.1. Ten seconds.
2. Wait until you return to the server, then run them locally. The fix is permanent.
3. If the server has any out-of-band management not recorded here (IPMI, a management agent, a router-side console), use it and document it in this file.

Not options: ping cannot change a firewall. WireGuard cannot carry a command. Syncthing syncs files, it does not execute them. There is no shell path until section 2 runs.

---

## 4. Laptop verification — PowerShell (run after the server fix)

```powershell
Get-NetAdapter | Where-Object {$_.InterfaceDescription -like "*WireGuard*"} | Format-Table Name,Status
Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -like "10.77.*"}
ping 10.77.0.1
Test-NetConnection 10.77.0.1 -Port 22
Test-NetConnection 10.77.0.1 -Port 8100
```

Expected:
- WireGuard adapter Up
- Address 10.77.0.2
- Ping replies
- Port 22 TcpTestSucceeded : True
- Port 8100 TcpTestSucceeded : True

If port 22 is still False, the server fix did not apply. Re-check section 2.2 ordering.

---

## 5. WireGuard lives on Windows, not WSL

WSL2 sits behind Hyper-V NAT and has no global IPv6. The tunnel must terminate on Windows.

- Keep the WireGuard app tunnel active on Windows.
- WSL can reach 10.77.0.1 through Windows routing in most setups, but Windows-side SSH and VS Code are the reliable path.
- Optional, to give WSL the host network including IPv6: on Windows 11 22H2+ create C:\Users\<you>\.wslconfig with:

```
[wsl2]
networkingMode=mirrored
```

Then run `wsl --shutdown` and reopen. This is optional. Do not let it block work.

---

## 6. SSH from Windows

```powershell
ssh harmos@10.77.0.1
```

If ssh is not recognized:

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
```

Create C:\Users\<you>\.ssh\config:

```
Host harmos-server
  HostName 10.77.0.1
  User harmos
  ServerAliveInterval 30
  ServerAliveCountMax 6
  TCPKeepAlive yes
```

Then: `ssh harmos-server`

First connection will ask to accept the host key. Verify the fingerprint against the server if a helper is available.

---

## 7. VS Code — one window for everything, including Claude Code

Use the WINDOWS VS Code app. Do not use a WSL window for this.

1. Install the "Remote - SSH" extension.
2. Ctrl+Shift+P → Remote-SSH: Connect to Host → harmos-server
3. Open folder: /data/Omen/AI_Projects/Harmos AI

You now have editor + integrated terminal on the server. Git, files, tests, and Claude Code all run there. No local copy of the repo is needed.

Command line equivalent:

```powershell
code --remote ssh-remote+harmos-server "/data/Omen/AI_Projects/Harmos AI"
```

---

## 8. tmux and Claude Code

Claude Code must run inside tmux so it survives disconnects.

```bash
tmux attach -t harmos
```

If the session does not exist:

```bash
tmux new -s harmos -d
tmux attach -t harmos
```

Inside tmux, run your normal Claude command. Detach with Ctrl-b then d. Closing VS Code or losing the network does not stop the session.

If `tmux new` exits immediately, diagnose:

```bash
tmux -V
echo "TERM=$TERM SHELL=$SHELL"
ls -l ~/.tmux.conf
tmux new -s harmos -d && tmux ls
```

Detached creation succeeding means the config is fine; attach from a plain terminal.

---

## 9. WebUI over the tunnel

After section 2 runs, open in the laptop browser:

```
http://10.77.0.1:8100
```

Knowledge collection "Harmos" (id 60b0ebb9-68fd-4c1d-84ae-27a6195f8dcb) holds the 13 corpus files. Retrieval was verified working: SHA-512 / ~2^170.7 with citations to CBOM.json and THREAT_MODEL.md.

Do NOT expose 8100 to the public internet. Tunnel only.

---

## 10. Post-access hardening (only after SSH works)

### 10.1 Key-based auth
On Windows:

```powershell
ssh-keygen -t ed25519 -C "harmos-laptop"
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh harmos@10.77.0.1 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
ssh -i $env:USERPROFILE\.ssh\id_ed25519 harmos@10.77.0.1
```

### 10.2 Disable password auth — ONLY after key login is proven
On the server:

```bash
sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo systemctl restart ssh
```

Keep a second session open while testing so you cannot lock yourself out.

### 10.3 Firewall posture to keep
- Default deny incoming.
- 22 allowed from 192.168.18.0/24 (LAN) and on wg0 (tunnel), both BEFORE the deny.
- 8100 allowed on lo, docker0, and wg0 only.
- 51820/udp allowed on wlp10s0 only.
- 11434 / 11435 never exposed.

### 10.4 Rotate the laptop WireGuard key
The laptop keypair was generated on the server so the tunnel could be completed before departure. Once connected, generate a fresh keypair on the laptop and update the server peer. Do this over a working session, and keep the old peer until the new one handshakes.

---

## 11. Persistence and power

Verify on the server:

```bash
sudo systemctl is-enabled wg-quick@wg0
systemctl is-enabled ssh
systemctl is-masked sleep.target suspend.target hibernate.target hybrid-sleep.target
```

Expected: enabled, enabled, and all four masked.

Stay on Wi-Fi (wlp10s0). Ethernet enp9s0 is down; switching interfaces changes the IPv6 endpoint.

---

## 12. Dynamic IPv6 prefix

The server IPv6 lease is dynamic (~24 h). If the prefix changes, the laptop Endpoint becomes stale.

Publish the current address to a Syncthing-synced file so the laptop can read it:

```bash
ip -6 addr show wlp10s0 scope global | awk '/inet6/ && !/temporary/ {print $2}' | cut -d/ -f1 > ~/wg-endpoint.txt
```

Add a systemd timer or cron entry to refresh it. On the laptop, update the tunnel Endpoint to the new address if it changes.

---

## 13. Troubleshooting matrix

| Symptom | Meaning | Action |
|---|---|---|
| No WireGuard adapter on Windows | Tunnel not installed/activated | Install WireGuard for Windows, import laptop.conf, Activate |
| Handshake absent in WireGuard app | Endpoint unreachable or key mismatch | Check IPv6 ping, CPE inbound UDP 51820, config keys |
| Ping 10.77.0.1 works, SSH timeout | UFW deny before wg0 allow | Run section 2.1 |
| SSH "connection refused" | sshd not listening | systemctl status ssh, ss -tlnp |
| SSH "permission denied" | Firewall fixed, auth issue | Check user, key, password auth setting |
| Port 22 True but 8100 False | WebUI rule missing | Confirm insert 2 applied and reload ran |
| VS Code Remote-SSH fails but ssh works | VS Code Server download or extension issue | Check server internet, reinstall Remote-SSH extension |
| WSL cannot reach 10.77.0.1 | Hyper-V NAT isolation | Use Windows-side SSH/VS Code, or mirrored networking |
| Everything worked, then stopped | IPv6 prefix rotated | Section 12, update Endpoint |

---

## 14. Rollback

If a rule must be removed:

```bash
sudo ufw status numbered
sudo ufw delete <number>
sudo ufw reload
```

Delete by the CURRENT number, and re-list after each deletion because numbers shift.

Do NOT run `ufw disable`. That would expose every service, including Ollama and WebUI, to the network.

---

## 15. Do NOT

- Do not port-forward 22, 8100, 11434, or 11435 on the router.
- Do not expose Open WebUI or Ollama publicly.
- Do not enable Surfshark or any other VPN while working; it reroutes or breaks the tunnel and inserts a third party.
- Do not paste the WireGuard private key into chat or any shared document.
- Do not run `git add -A` in the main repo. Other workers have uncommitted edits.
- Do not overwrite WIRE_FORMAT.md. v2 is a separate draft until frozen.

---

## 16. Resume work checklist (after access is restored)

1. Confirm access: ssh, tmux, VS Code, WebUI.
2. Run the founder battery:
   ```bash
   bash /home/harmos/harmos-setup/agent/test_bundle_guard.sh
   ```
3. Send Claude the resolver decision prompt:
   - Absent __init__ rule applies only when the ancestor __init__.py exists in source HEAD.
   - Add harmos-sdk-python as a package root; search all tracked Python package roots.
   - Do NOT narrow the T3 boundary. Accept the smaller cloud surface.
4. After Claude's corrected battery passes, preserve and rebuild:
   ```bash
   mv /data/Omen/AI_Projects/harmos-builder /data/Omen/AI_Projects/harmos-builder-unclosed-evidence-2
   HARMOS_SNAPSHOT_ALLOW_REAL=1 \
   HARMOS_SNAPSHOT_REPO="/data/Omen/AI_Projects/Harmos AI" \
   HARMOS_SNAPSHOT_DEST="/data/Omen/AI_Projects/harmos-builder" \
   bash /home/harmos/harmos-setup/agent/snapshot_builder.sh
   ```
5. Expect V1–V7 PASS, closure 0 forbidden, one SANITIZED_BUILDER_OK.
6. Prove the guard on the new builder with a small frontend bundle; expect BUNDLE_GUARD_OK.
7. C21 lifts. Record F46 and D152 with the corrected measured counts.
8. First product task: Svelte 5 additive frontend polish, registry-bound, no framework migration.
9. Transfer local drafts from C:\Users\<you>\Documents\Harmos-Drafts into the repo by explicit path, review, and commit.

---

## 17. Diagnostic collection

### Server
```bash
hostname
sudo wg show
sudo ss -ulnp | grep 51820
sudo ss -tlnp | grep ':22'
sudo ufw status numbered
ip -6 addr show wlp10s0 scope global
systemctl is-active ssh wg-quick@wg0
```

### Laptop (PowerShell)
```powershell
hostname
Get-NetAdapter | Where-Object {$_.InterfaceDescription -like "*WireGuard*"} | Format-Table Name,Status
Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -like "10.77.*"}
Get-NetIPAddress -AddressFamily IPv6 | Where-Object {$_.IPAddress -notlike "fe80*" -and $_.IPAddress -ne "::1"}
ping 10.77.0.1
Test-NetConnection 10.77.0.1 -Port 22
Test-NetConnection 10.77.0.1 -Port 8100
```

Paste both outputs when asking for help. Do not include private keys.
